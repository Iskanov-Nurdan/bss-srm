"""Возвраты оплаты (EDU-19) и скидки по зачислениям (EDU-18). Согласование - движок apps.workflow.

Деньги только Decimal. Возврат: заявление -> согласование -> выплата исходящим платежом (проводка расхода).
Скидка: до порога утверждается сразу, сверх порога - через согласование; действует только утверждённая и
уменьшает лишь неоплаченную часть графика (оплаченные счета не меняются). Пороги - settings.FINANCE_*."""

from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.audit import services as audit
from apps.common.exceptions import conflict, permission_denied, validation_error
from apps.platform_events import services as platform_events
from apps.workflow import services as workflow
from apps.workflow.models import InstanceStatus, WorkflowAssignee

from . import access, services
from .models import (
    Discount,
    DiscountKind,
    DiscountStatus,
    Invoice,
    InvoiceLine,
    Payment,
    PaymentAllocation,
    PaymentStatus,
    Refund,
    RefundStatus,
)
from .money import money, q2

ZERO = Decimal("0.00")
HUNDRED = Decimal("100")
LIVE_REFUND = (RefundStatus.REQUESTED, RefundStatus.APPROVAL, RefundStatus.APPROVED, RefundStatus.PAID)


def _enrollment(actor, enrollment_id, code, field="enrollment_id", lock=True):
    from apps.education.models import Enrollment

    found = access.enrollments_for(actor, code).filter(pk=enrollment_id).values_list("pk", flat=True).first()
    qs = Enrollment.objects.select_related("student__person", "student__branch__company", "group")
    if lock:
        qs = qs.select_for_update(of=("self",))
    enrollment = qs.filter(pk=found).first() if found else None
    if enrollment is None:
        raise validation_error({field: ["Зачисление не найдено."]})
    return enrollment


# ============================================================== возвраты
def _allocated(enrollment, payment=None):
    ids = Invoice.objects.filter(lines__enrollment=enrollment).values("pk")
    qs = PaymentAllocation.objects.filter(
        invoice_id__in=ids, reversed_at__isnull=True, payment__status=PaymentStatus.POSTED
    )
    if payment is not None:
        qs = qs.filter(payment=payment)
    return qs.aggregate(t=Sum("amount"))["t"] or ZERO


def _refunded(enrollment=None, payment=None, exclude=None):
    qs = Refund.objects.filter(status__in=LIVE_REFUND)
    if enrollment is not None:
        qs = qs.filter(enrollment=enrollment)
    if payment is not None:
        qs = qs.filter(payment=payment)
    if exclude is not None:
        qs = qs.exclude(pk=exclude)
    return qs.aggregate(t=Sum("amount"))["t"] or ZERO


def payment_remaining(payment, enrollment, exclude=None):
    """Сколько по платежу можно ещё вернуть: зачтённое в счета зачисления минус уже заявленные возвраты."""
    return q2(max(ZERO, _allocated(enrollment, payment) - _refunded(payment=payment, exclude=exclude)))


def used_share(enrollment, today=None):
    """Доля отработанного периода по датам группы (ASSUMPTION: линейно по дням; дат конца нет - всё отработано)."""
    today = today or timezone.localdate()
    group = enrollment.group
    start = group.start_date or enrollment.start_date
    if today < start:
        return ZERO
    end = group.end_date
    if end is None or end < start:
        return Decimal("1")
    total = (end - start).days + 1
    elapsed = min(total, (today - start).days + 1)
    return Decimal(elapsed) / Decimal(total)


def calculate_refund(enrollment, payment, exclude=None, today=None):
    paid = q2(_allocated(enrollment) - _refunded(enrollment=enrollment, exclude=exclude))
    unused = max(ZERO, paid - enrollment.price * used_share(enrollment, today))
    penalty = Decimal(str(settings.FINANCE_REFUND_PENALTY_PERCENT))
    gross = q2(unused * (HUNDRED - penalty) / HUNDRED)
    return q2(min(gross, payment_remaining(payment, enrollment, exclude)))


def _refund_locked(actor, pk, code="education.refunds.view"):
    found = access.refunds_for(actor, code).filter(pk=pk).values_list("pk", flat=True).first()
    return services._need(services._lock(Refund, found))


@transaction.atomic
def create_refund(actor, data):
    enrollment = _enrollment(actor, data.get("enrollment_id"), "education.refunds.create")
    branch = enrollment.student.branch
    access.require(actor, "education.refunds.create", branch.pk)
    reason = (data.get("reason") or "").strip()
    if not reason:
        raise validation_error({"reason": ["Укажите причину возврата."]})
    with transaction.atomic():
        payment = Payment.objects.select_for_update(of=("self",)).filter(pk=data.get("payment_id")).first()
        if payment is None or payment.direction != "incoming" or payment.company_id != branch.company_id:
            raise validation_error({"payment_id": ["Платёж не найден."]})
        if payment.status != PaymentStatus.POSTED:
            raise conflict("Вернуть можно только проведённый платёж.", "invalid_state")
        remaining = payment_remaining(payment, enrollment)
        if remaining <= 0:
            raise conflict(
                "По платежу нечего возвращать.",
                "refund_exceeds_payment",
                {"payment_id": ["Нет оплаченного остатка."]},
            )
        calculated = calculate_refund(enrollment, payment)
        requested = money(data["amount"], "amount") if data.get("amount") is not None else calculated
        if requested > remaining:
            raise conflict(
                "Сумма возврата больше оплаченного по платежу.",
                "refund_exceeds_payment",
                {"amount": ["Больше остатка платежа."]},
            )
        if requested > calculated:
            raise conflict(
                "Сумма больше расчётной неотработанной части.",
                "refund_exceeds_calculation",
                {"amount": ["Больше расчёта."]},
            )
        if requested <= 0:
            raise conflict("Нечего возвращать: период уже отработан.", "nothing_to_refund")
        refund = Refund.objects.create(
            enrollment=enrollment,
            payment=payment,
            company_id=branch.company_id,
            branch=branch,
            reason=reason[:500],
            calculated_amount=calculated,
            amount=requested,
            created_by=actor,
        )
        audit.log(
            "finance.refund_created",
            refund,
            actor,
            {"amount": str(requested), "calculated": str(calculated)},
            object_type="finance",
        )
    return refund


def submit_refund(actor, pk):
    with transaction.atomic():
        refund = _refund_locked(actor, pk)
        access.require(actor, "education.refunds.create", refund.branch_id)
        if refund.status != RefundStatus.REQUESTED:
            raise conflict("Заявление уже отправлено или закрыто.", "invalid_state")
        payment = Payment.objects.select_for_update(of=("self",)).get(pk=refund.payment_id)
        if refund.amount > payment_remaining(payment, refund.enrollment, exclude=refund.pk):
            raise conflict("Сумма возврата больше оплаченного по платежу.", "refund_exceeds_payment")
        threshold = Decimal(str(settings.FINANCE_REFUND_DIRECTOR_THRESHOLD))
        instance = workflow.start(
            "refund_approval",
            object_type="refund",
            object_id=refund.pk,
            initiator=actor,
            title=f"Возврат {refund.amount} KGS",
            context={
                "amount": refund.amount,
                # по всем возвратам зачисления: дробление не обходит директора
                "needs_director": _refunded(enrollment=refund.enrollment) >= threshold,
                "branch_id": refund.branch_id,
            },
        )
        if instance.status == InstanceStatus.FAILED:
            raise conflict("Не найдены согласующие для возврата.", "no_approvers")
        refund.status, refund.workflow_instance_id = RefundStatus.APPROVAL, instance.pk
        refund.save(update_fields=["status", "workflow_instance_id", "updated_at"])
        audit.log("finance.refund_submitted", refund, actor, {}, object_type="finance")
    return refund


def _approvers(instance):
    return set(
        WorkflowAssignee.objects.filter(step__instance=instance, decision="approved").values_list(
            "user_id", flat=True
        )
    )


def _by_instance(model, instance):
    return model.objects.select_for_update(of=("self",)).get(pk=instance.object_id)


def on_refund_approved(instance):
    refund = _by_instance(Refund, instance)
    forbidden = {refund.created_by_id, refund.payment.posted_by_id} - {None}
    if _approvers(instance) & forbidden:
        raise permission_denied("Согласует не тот, кто оформил заявление или принял платёж.")
    refund.status, refund.decided_at = RefundStatus.APPROVED, timezone.now()
    refund.save(update_fields=["status", "decided_at", "updated_at"])
    audit.log("finance.refund_approved", refund, None, {}, object_type="finance")


def on_refund_rejected(instance):
    refund = _by_instance(Refund, instance)
    refund.status, refund.decided_at = RefundStatus.REJECTED, timezone.now()
    refund.save(update_fields=["status", "decided_at", "updated_at"])
    audit.log(
        "finance.refund_rejected", refund, None, {"reason": instance.failure_reason}, object_type="finance"
    )


def on_refund_returned(instance):
    refund = _by_instance(Refund, instance)
    refund.status, refund.workflow_instance_id = RefundStatus.REQUESTED, None
    refund.save(update_fields=["status", "workflow_instance_id", "updated_at"])


def pay_refund(actor, pk, data):
    """Выплата согласованного возврата: исходящий платёж проводится сразу (проводка расхода). Повтор - 409."""
    with transaction.atomic():
        refund = _refund_locked(actor, pk)
        access.require(actor, "education.refunds.update", refund.branch_id)
        if refund.status != RefundStatus.APPROVED:
            raise conflict("Выплатить можно только согласованный возврат.", "invalid_state")
        payment = Payment.objects.select_for_update(of=("self",)).get(pk=refund.payment_id)
        if refund.amount > payment_remaining(payment, refund.enrollment, exclude=refund.pk):
            raise conflict("Сумма возврата больше оплаченного по платежу.", "refund_exceeds_payment")
        account = services._visible_account(actor, data.get("account_id"), "finance.payments.create")
        if account.company_id != refund.company_id:
            raise validation_error({"account_id": ["Счёт другой компании."]})
        now = timezone.now()
        number = services._next_number("payment", None, now.year)
        out = Payment.objects.create(
            number=f"P-{now.year}-{number:06d}",
            company_id=refund.company_id,
            branch_id=refund.branch_id,
            account=account,
            payer=refund.enrollment.student.person,
            direction="outgoing",
            method=data["method"],
            amount=refund.amount,
            paid_at=now,
            # номер в ссылке: после сторно выплаты тот же возврат можно выплатить снова
            external_ref=f"refund:{refund.pk}:{number}",
            comment=f"Возврат по платежу {payment.number}"[:500],
            created_by=actor,
        )
        services._post_locked(actor, out, data.get("category_id"))
        refund.status, refund.payout_payment, refund.paid_at = RefundStatus.PAID, out, now
        refund.save(update_fields=["status", "payout_payment", "paid_at", "updated_at"])
        audit.log("finance.refund_paid", refund, actor, {"payment": str(out.pk)}, object_type="finance")
        platform_events.publish(
            "finance.refund.paid",
            {"refund_id": str(refund.pk), "amount": str(refund.amount)},
            aggregate_type="refund",
            aggregate_id=refund.pk,
        )
    return refund


def before_payment_reversal(actor, payment):
    """Платёж с возвратом сторнировать нельзя: деньги ушли бы дважды. Сторно самой выплаты возвращает заявлению
    статус «согласован», чтобы его можно было выплатить снова."""
    if Refund.objects.filter(payment=payment, status__in=LIVE_REFUND).exists():
        raise conflict("По платежу есть возврат: сторно невозможно.", "payment_has_refund")
    refund = Refund.objects.select_for_update(of=("self",)).filter(payout_payment=payment).first()
    if refund is not None:
        refund.status, refund.payout_payment, refund.paid_at = RefundStatus.APPROVED, None, None
        refund.save(update_fields=["status", "payout_payment", "paid_at", "updated_at"])
        audit.log(
            "finance.refund_payout_reversed",
            refund,
            actor,
            {"payment": str(payment.pk)},
            object_type="finance",
        )


# ============================================================== скидки
def _discount_locked(actor, pk, code="education.discounts.view"):
    found = access.discounts_for(actor, code).filter(pk=pk).values_list("pk", flat=True).first()
    return services._need(services._lock(Discount, found))


def _discount_amount(kind, value, price):
    if kind == DiscountKind.PERCENT:
        if not (ZERO < value <= HUNDRED):
            raise validation_error({"value": ["Процент от 0 до 100."]})
        return q2(price * value / HUNDRED)
    return value


@transaction.atomic
def create_discount(actor, data):
    enrollment = _enrollment(actor, data.get("enrollment_id"), "education.discounts.create")
    branch = enrollment.student.branch
    access.require(actor, "education.discounts.create", branch.pk)
    reason = (data.get("reason") or "").strip()
    if not reason:
        raise validation_error({"reason": ["Укажите основание скидки."]})
    kind = data.get("kind")
    value = money(data.get("value"), "value")
    vf, vt = data.get("valid_from"), data.get("valid_to")
    if vf and vt and vt < vf:
        raise validation_error({"valid_to": ["Конец периода раньше начала."]})
    with transaction.atomic():
        price = enrollment.price
        amount = _discount_amount(kind, value, price)
        taken = (
            Discount.objects.filter(
                enrollment=enrollment, status__in=[DiscountStatus.REQUESTED, DiscountStatus.APPROVED]
            ).aggregate(t=Sum("amount"))["t"]
            or ZERO
        )
        if amount <= 0 or amount + taken > price:
            raise conflict(
                "Скидка больше стоимости зачисления.",
                "discount_exceeds_amount",
                {"value": ["Превышает цену с учётом других скидок."]},
            )
        percent = q2(amount * HUNDRED / price)
        # пороги - по сумме всех скидок зачисления, иначе большую скидку можно провести частями без согласования
        total_percent = q2((amount + taken) * HUNDRED / price)
        auto = total_percent <= Decimal(str(settings.FINANCE_DISCOUNT_AUTO_PERCENT))
        discount = Discount.objects.create(
            enrollment=enrollment,
            branch=branch,
            kind=kind,
            value=value,
            amount=amount,
            percent=percent,
            reason=reason[:500],
            valid_from=vf,
            valid_to=vt,
            created_by=actor,
        )
        audit.log(
            "finance.discount_created",
            discount,
            actor,
            {"amount": str(amount), "percent": str(percent)},
            object_type="finance",
        )
        if auto:
            discount.auto_approved = True
            _approve(discount, actor)
        else:
            needs_director = total_percent >= Decimal(str(settings.FINANCE_DISCOUNT_DIRECTOR_PERCENT))
            instance = workflow.start(
                "discount_approval",
                object_type="discount",
                object_id=discount.pk,
                initiator=actor,
                title=f"Скидка {percent}% ({amount} KGS)",
                context={"percent": total_percent, "amount": amount, "needs_director": needs_director},
            )
            if instance.status == InstanceStatus.FAILED:
                raise conflict("Не найдены согласующие для скидки.", "no_approvers")
            discount.workflow_instance_id = instance.pk
            discount.save(update_fields=["workflow_instance_id", "updated_at"])
    return discount


def _approve(discount, actor):
    discount.status, discount.decided_at = DiscountStatus.APPROVED, timezone.now()
    discount.save()
    audit.log(
        "finance.discount_approved", discount, actor, {"auto": discount.auto_approved}, object_type="finance"
    )
    apply_discount(discount, actor)


def apply_discount(discount, actor=None):
    """Уменьшает неоплаченные счета графика (по срокам); оплаченную часть не трогает. Нет графика - ждёт его создания."""
    remaining = discount.amount
    invoices = list(
        Invoice.objects.select_for_update(of=("self",))
        .filter(
            pk__in=InvoiceLine.objects.filter(enrollment=discount.enrollment).values("invoice_id"),
            status__in=services.OPEN_INVOICE,
        )
        .order_by("due_on", "pk")
    )
    for inv in invoices:
        cut = min(remaining, q2(inv.total - inv.paid_total))
        if cut <= 0:
            continue
        line = inv.lines.filter(enrollment=discount.enrollment).first()
        line.discount, line.amount = q2(line.discount + cut), q2(line.amount - cut)
        line.save(update_fields=["discount", "amount"])
        inv.total = q2(inv.total - cut)
        inv.save(update_fields=["total", "updated_at"])
        services._refresh_invoice(inv)
        remaining -= cut
    applied = q2(discount.amount - remaining)
    if invoices:
        discount.applied_amount = applied
        discount.save(update_fields=["applied_amount", "updated_at"])
        audit.log(
            "finance.discount_applied", discount, actor, {"applied": str(applied)}, object_type="finance"
        )


def on_discount_approved(instance):
    discount = _by_instance(Discount, instance)
    if instance.initiator_id in _approvers(instance):
        raise permission_denied("Нельзя согласовывать свою скидку.")
    _approve(discount, None)


def on_discount_rejected(instance):
    discount = _by_instance(Discount, instance)
    discount.status, discount.decided_at = DiscountStatus.REJECTED, timezone.now()
    discount.save(update_fields=["status", "decided_at", "updated_at"])
    audit.log("finance.discount_rejected", discount, None, {}, object_type="finance")


def on_discount_cancelled(instance):
    discount = _by_instance(Discount, instance)
    discount.status = DiscountStatus.CANCELLED
    discount.save(update_fields=["status", "updated_at"])
    audit.log("finance.discount_cancelled", discount, instance.initiator, {}, object_type="finance")


def cancel_discount(actor, pk):
    with transaction.atomic():
        discount = _discount_locked(actor, pk)
        access.require(actor, "education.discounts.create", discount.branch_id)
        if discount.status == DiscountStatus.APPROVED and discount.applied_amount > 0:
            raise conflict("Скидка уже применена к графику.", "discount_applied")
        if discount.status == DiscountStatus.REQUESTED and discount.workflow_instance_id:
            workflow.cancel(actor, discount.workflow_instance_id, "Заявка на скидку отозвана")
            discount.refresh_from_db()
            if discount.status == DiscountStatus.CANCELLED:
                return discount
        if discount.status not in (DiscountStatus.REQUESTED, DiscountStatus.APPROVED):
            raise conflict("Скидка уже закрыта.", "invalid_state")
        discount.status = DiscountStatus.CANCELLED
        discount.save(update_fields=["status", "updated_at"])
        audit.log("finance.discount_cancelled", discount, actor, {}, object_type="finance")
    return discount


def approved_unscheduled_total(enrollment):
    """Утверждённые скидки, ещё не вошедшие в график (график создаётся после них)."""
    return (
        Discount.objects.filter(enrollment=enrollment, status=DiscountStatus.APPROVED).aggregate(
            t=Sum("amount")
        )["t"]
        or ZERO
    )


def register_handlers():
    from apps.workflow.handlers import register_handler

    for name, fn in (
        ("finance.refund.approved", on_refund_approved),
        ("finance.refund.rejected", on_refund_rejected),
        ("finance.refund.returned", on_refund_returned),
        ("finance.discount.approved", on_discount_approved),
        ("finance.discount.rejected", on_discount_rejected),
        ("finance.discount.cancelled", on_discount_cancelled),
    ):
        register_handler(name, fn)
