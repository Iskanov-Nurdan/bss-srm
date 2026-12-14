"""Все мутации финансов. Каждая функция: transaction.atomic() + select_for_update, проверки видимости
(404) и права (403), аудит, события outbox. Деньги - только Decimal (`money.py`), валюта KGS."""

import datetime as dt
import uuid
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import Case, DecimalField, F, Sum, When
from django.utils import timezone

from apps.audit import services as audit
from apps.common.exceptions import conflict, not_found, validation_error
from apps.directory.models import Person
from apps.organizations.models import Branch, Company
from apps.platform_events import services as platform_events

from . import access
from .models import (
    Direction,
    FinAccount,
    FinCategory,
    Invoice,
    InvoiceLine,
    InvoiceStatus,
    NumberCounter,
    Payment,
    PaymentAllocation,
    PaymentStatus,
    Transaction,
    TxStatus,
)
from .money import money, q2

ZERO = Decimal("0.00")
OPEN_INVOICE = (InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID, InvoiceStatus.OVERDUE)


def _today():
    return timezone.localdate()


def _lock(model, pk):
    """Строка под блокировкой; невидимая/несуществующая - None."""
    return model.objects.select_for_update(of=("self",)).filter(pk=pk).first()


def _need(obj):
    if obj is None:
        raise not_found()
    return obj


def _next_number(kind, company, year):
    counter, _ = NumberCounter.objects.get_or_create(kind=kind, company=company, year=year)
    counter = NumberCounter.objects.select_for_update().get(pk=counter.pk)
    counter.last += 1
    counter.save(update_fields=["last"])
    return counter.last


def _branch_for(company, branch_id, field="branch_id"):
    if not branch_id:
        return None
    branch = Branch.objects.filter(pk=branch_id, is_active=True).first()
    if branch is None or branch.company_id != company.pk:
        raise validation_error({field: ["Филиал не найден или не относится к компании."]})
    return branch


def _company(company_id, field="company_id"):
    company = Company.objects.filter(pk=company_id, is_active=True).first() if company_id else None
    if company is None:
        raise validation_error({field: ["Компания не найдена."]})
    return company


# ============================================================ счета и кассы
def account_balance(account, on=None):
    """Остаток вычисляется: открывающий + проведённые (в т.ч. сторнированные и их сторно) приходы - расходы."""
    qs = account.transactions.filter(status__in=[TxStatus.POSTED, TxStatus.REVERSED])
    if on is not None:
        qs = qs.filter(occurred_on__lte=on)
    signed = Case(
        When(direction=Direction.IN, then=F("amount")),
        default=-F("amount"),
        output_field=DecimalField(max_digits=14, decimal_places=2),
    )
    total = qs.aggregate(t=Sum(signed))["t"] or ZERO
    return q2(account.opening_balance + total)


def create_account(actor, data):
    company = _company(data.get("company_id"))
    branch = _branch_for(company, data.get("branch_id"))
    access.require(actor, "finance.accounts.create", branch.pk if branch else None)
    name = (data.get("name") or "").strip()
    if not name:
        raise validation_error({"name": ["Укажите название."]})
    if FinAccount.objects.filter(company=company, name=name).exists():
        raise validation_error({"name": ["Счёт с таким названием уже есть в компании."]})
    opening = money(data.get("opening_balance", "0"), "opening_balance", allow_zero=True)
    with transaction.atomic():
        acc = FinAccount.objects.create(
            company=company,
            branch=branch,
            kind=data["kind"],
            name=name,
            number=(data.get("number") or "").strip(),
            opening_balance=opening,
            created_by=actor,
        )
        audit.log("finance.account_created", acc, actor, {"kind": acc.kind, "company": str(company.pk)})
    return acc


def update_account(actor, pk, data):
    with transaction.atomic():
        acc = _need(
            _lock(FinAccount, access.accounts_for(actor).filter(pk=pk).values_list("pk", flat=True).first())
        )
        access.require(actor, "finance.accounts.update", acc.branch_id)
        changes = {}
        if "name" in data:
            name = (data["name"] or "").strip()
            if not name:
                raise validation_error({"name": ["Укажите название."]})
            if FinAccount.objects.filter(company=acc.company_id, name=name).exclude(pk=acc.pk).exists():
                raise validation_error({"name": ["Счёт с таким названием уже есть в компании."]})
            changes["name"] = name
        if "number" in data:
            changes["number"] = (data["number"] or "").strip()
        if "is_active" in data:
            changes["is_active"] = bool(data["is_active"])
        if "opening_balance" in data:
            if acc.transactions.exists():
                raise conflict("Остаток на начало нельзя менять после операций.", "account_has_operations")
            changes["opening_balance"] = money(data["opening_balance"], "opening_balance", allow_zero=True)
        for k, v in changes.items():
            setattr(acc, k, v)
        acc.save()
        audit.log("finance.account_updated", acc, actor, {k: str(v) for k, v in changes.items()})
    return acc


def archive_account(actor, pk):
    with transaction.atomic():
        acc = _need(
            _lock(FinAccount, access.accounts_for(actor).filter(pk=pk).values_list("pk", flat=True).first())
        )
        access.require(actor, "finance.accounts.archive", acc.branch_id)
        if acc.transactions.exists() or acc.payments.exists():
            raise conflict("Счёт с операциями не закрывается.", "account_has_operations")
        acc.soft_delete(actor)
        audit.log("finance.account_archived", acc, actor)
    return acc


# ================================================================== статьи
def _category_fields(data, instance=None):
    out = {}
    if instance is None or "code" in data:
        code = (data.get("code") or "").strip()
        if not code:
            raise validation_error({"code": ["Укажите код."]})
        if FinCategory.all_objects.filter(code=code).exclude(pk=getattr(instance, "pk", None)).exists():
            raise validation_error({"code": ["Код уже занят."]})
        out["code"] = code
    if instance is None or "title" in data:
        title = (data.get("title") or "").strip()
        if not title:
            raise validation_error({"title": ["Укажите название."]})
        out["title"] = title
    if instance is None:
        out["direction"] = data["direction"]
    if "is_active" in data:
        out["is_active"] = bool(data["is_active"])
    if data.get("parent_id"):
        parent = FinCategory.objects.filter(pk=data["parent_id"]).first()
        if parent is None or (instance is not None and parent.pk == instance.pk):
            raise validation_error({"parent_id": ["Родительская статья не найдена."]})
        if parent.direction != (instance.direction if instance else data["direction"]):
            raise validation_error({"parent_id": ["Направление должно совпадать с родительской статьёй."]})
        out["parent"] = parent
    return out


def create_category(actor, data):
    access.require_any(actor, "finance.transactions.create")
    fields = _category_fields(data)
    with transaction.atomic():
        cat = FinCategory.objects.create(created_by=actor, **fields)
        audit.log("finance.category_created", cat, actor, {"code": cat.code})
    return cat


def update_category(actor, pk, data):
    access.require_any(actor, "finance.transactions.update")
    with transaction.atomic():
        cat = _need(_lock(FinCategory, pk))
        for k, v in _category_fields(data, cat).items():
            setattr(cat, k, v)
        cat.save()
        audit.log("finance.category_updated", cat, actor)
    return cat


def archive_category(actor, pk):
    access.require_any(actor, "finance.transactions.approve")
    with transaction.atomic():
        cat = _need(_lock(FinCategory, pk))
        if (
            Transaction.objects.filter(category=cat).exists()
            or FinCategory.objects.filter(parent=cat).exists()
        ):
            raise conflict("Статья используется.", "category_in_use")
        cat.soft_delete(actor)
        audit.log("finance.category_archived", cat, actor)
    return cat


# =============================================================== операции
def _visible_account(actor, account_id, code, field="account_id"):
    """Счёт для действия: если нет права просмотра счёта или записи - ошибка поля без раскрытия существования."""
    acc = FinAccount.objects.filter(pk=account_id).first() if account_id else None
    if acc is None or not access.get_access_context(actor).has_perm_in(code, branch_id=acc.branch_id):
        raise validation_error({field: ["Счёт не найден."]})
    if not acc.is_active:
        raise validation_error({field: ["Счёт закрыт для операций."]})
    return acc


def _category_for(direction, category_id):
    """direction - направление операции (in/out) или статьи (income/expense)."""
    if not category_id:
        return None
    wanted = {"in": "income", "out": "expense"}.get(direction, direction)
    cat = FinCategory.objects.filter(pk=category_id, is_active=True).first()
    if cat is None or cat.direction != wanted:
        raise validation_error({"category_id": ["Статья не найдена или не подходит по направлению."]})
    return cat


def create_transaction(actor, data):
    acc = _visible_account(actor, data.get("account_id"), "finance.transactions.create")
    cat = _category_for(data["direction"], data.get("category_id"))
    with transaction.atomic():
        tx = Transaction.objects.create(
            company=acc.company,
            branch=acc.branch,
            account=acc,
            direction=data["direction"],
            amount=money(data.get("amount")),
            occurred_on=data["occurred_on"],
            category=cat,
            description=(data.get("description") or "")[:500],
            created_by=actor,
        )
        audit.log(
            "finance.transaction_created", tx, actor, {"amount": str(tx.amount), "direction": tx.direction}
        )
    return tx


def _tx_locked(actor, pk, view=True):
    qs = access.transactions_for(actor)
    first = qs.filter(pk=pk).values_list("pk", flat=True).first()
    return _need(_lock(Transaction, first))


def update_transaction(actor, pk, data):
    with transaction.atomic():
        tx = _tx_locked(actor, pk)
        access.require(actor, "finance.transactions.update", tx.branch_id)
        if tx.status != TxStatus.DRAFT:
            raise conflict("Проведённую операцию изменить нельзя: используйте сторно.", "immutable_record")
        if "direction" in data:
            tx.direction = data["direction"]
        if "amount" in data:
            tx.amount = money(data["amount"])
        if "occurred_on" in data:
            tx.occurred_on = data["occurred_on"]
        if "description" in data:
            tx.description = (data["description"] or "")[:500]
        if "category_id" in data or "direction" in data:
            tx.category = _category_for(tx.direction, data.get("category_id", tx.category_id))
        tx.save()
        audit.log("finance.transaction_updated", tx, actor)
    return tx


def _mark_posted(tx, actor):
    tx.status, tx.posted_by, tx.posted_at = TxStatus.POSTED, actor, timezone.now()
    tx.save(update_fields=["status", "posted_by", "posted_at", "updated_at"])


def post_transaction(actor, pk):
    with transaction.atomic():
        tx = _tx_locked(actor, pk)
        access.require(actor, "finance.transactions.approve", tx.branch_id)
        if tx.status != TxStatus.DRAFT:
            raise conflict("Операция уже проведена.", "invalid_state")
        if not tx.account.is_active:
            raise conflict("Счёт закрыт для операций.", "account_inactive")
        _mark_posted(tx, actor)
        audit.log("finance.transaction_posted", tx, actor, {"amount": str(tx.amount)})
        platform_events.publish(
            "finance.transaction.posted",
            {"transaction_id": str(tx.pk), "account_id": str(tx.account_id), "amount": str(tx.amount)},
            aggregate_type="transaction",
            aggregate_id=tx.pk,
        )
    return tx


def _reverse_one(tx, actor, reason):
    rev = Transaction.objects.create(
        company_id=tx.company_id,
        branch_id=tx.branch_id,
        account_id=tx.account_id,
        direction=Direction.OUT if tx.direction == Direction.IN else Direction.IN,
        amount=tx.amount,
        occurred_on=_today(),
        category_id=tx.category_id,
        payment_id=tx.payment_id,
        reversal_of=tx,
        transfer_group=tx.transfer_group,
        description=f"Сторно: {reason}"[:500],
        created_by=actor,
        status=TxStatus.DRAFT,
    )
    _mark_posted(rev, actor)
    tx.status = TxStatus.REVERSED
    tx.save(update_fields=["status", "updated_at"])  # единственное допустимое изменение проведённой записи
    return rev


def reverse_transaction(actor, pk, reason):
    reason = (reason or "").strip()
    if not reason:
        raise validation_error({"reason": ["Укажите причину."]})
    with transaction.atomic():
        tx = _tx_locked(actor, pk)
        access.require(actor, "finance.transactions.approve", tx.branch_id)
        if tx.reversal_of_id:
            raise conflict("Нельзя сторнировать сторно.", "invalid_state")
        if tx.status == TxStatus.REVERSED:
            raise conflict("Операция уже сторнирована.", "already_reversed")
        if tx.status != TxStatus.POSTED:
            raise conflict("Сторнируются только проведённые операции.", "invalid_state")
        if tx.payment_id:
            raise conflict("Операция создана платежом: сторнируйте платёж.", "payment_linked")
        legs = [tx]
        if tx.transfer_group:
            legs = list(
                Transaction.objects.select_for_update(of=("self",))
                .filter(transfer_group=tx.transfer_group, reversal_of__isnull=True)
                .order_by("pk")
            )
            for leg in legs:
                access.require(actor, "finance.transactions.approve", leg.branch_id)
                if leg.status != TxStatus.POSTED:
                    raise conflict("Перевод уже сторнирован.", "already_reversed")
        reversals = [_reverse_one(leg, actor, reason) for leg in legs]
        audit.log("finance.transaction_reversed", tx, actor, {"reason": reason, "legs": len(legs)})
    return reversals[0] if len(reversals) == 1 else next(r for r in reversals if r.reversal_of_id == tx.pk)


def transfer(actor, data):
    amount = money(data.get("amount"))
    if data.get("from_account_id") == data.get("to_account_id"):
        raise validation_error({"to_account_id": ["Счета перевода должны различаться."]})
    src = _visible_account(
        actor, data.get("from_account_id"), "finance.transactions.approve", "from_account_id"
    )
    dst = _visible_account(actor, data.get("to_account_id"), "finance.transactions.approve", "to_account_id")
    if src.company_id != dst.company_id:
        raise conflict(
            "Перевод между разными компаниями не поддерживается.",
            "cross_company_transfer",
            {"to_account_id": ["Счета принадлежат разным компаниям."]},
        )
    group = uuid.uuid4()
    with transaction.atomic():
        legs = []
        for acc, direction in ((src, Direction.OUT), (dst, Direction.IN)):
            leg = Transaction.objects.create(
                company=acc.company,
                branch=acc.branch,
                account=acc,
                direction=direction,
                amount=amount,
                occurred_on=data["occurred_on"],
                transfer_group=group,
                description=(data.get("description") or "Перевод между счетами")[:500],
                created_by=actor,
            )
            _mark_posted(leg, actor)
            legs.append(leg)
        audit.log("finance.transfer_posted", legs[0], actor, {"amount": str(amount), "group": str(group)})
    return legs


# ================================================================= платежи
def _outstanding(invoice):
    return q2(invoice.total - invoice.paid_total)


def _allocated(payment):
    return payment.allocations.filter(reversed_at__isnull=True).aggregate(t=Sum("amount"))["t"] or ZERO


def _refresh_invoice(invoice):
    """paid_total и статус пересчитываются из действующих распределений."""
    paid = (
        PaymentAllocation.objects.filter(
            invoice=invoice, reversed_at__isnull=True, payment__status=PaymentStatus.POSTED
        ).aggregate(t=Sum("amount"))["t"]
        or ZERO
    )
    invoice.paid_total = q2(paid)
    if invoice.status not in (InvoiceStatus.DRAFT, InvoiceStatus.VOID):
        late = invoice.due_on < _today()
        if invoice.paid_total >= invoice.total:
            invoice.status = InvoiceStatus.PAID
        elif invoice.paid_total > 0:
            invoice.status = InvoiceStatus.OVERDUE if late else InvoiceStatus.PARTIALLY_PAID
        else:
            invoice.status = InvoiceStatus.OVERDUE if late else InvoiceStatus.ISSUED
    invoice.save(update_fields=["paid_total", "status", "updated_at"])


def _person(person_id, field="payer_id"):
    if not person_id:
        return None
    person = Person.objects.filter(pk=person_id, merged_into__isnull=True).first()
    if person is None:
        raise validation_error({field: ["Лицо не найдено."]})
    return person


def _paid_at(value):
    value = value or timezone.now()
    if value > timezone.now() + dt.timedelta(minutes=5):
        raise validation_error({"paid_at": ["Дата платежа не может быть в будущем."]})
    return value


def create_payment(actor, data):
    acc = _visible_account(actor, data.get("account_id"), "finance.payments.create")
    ext = (data.get("external_ref") or "").strip() or None
    if ext and Payment.objects.filter(account=acc, external_ref=ext).exists():
        raise conflict("Платёж с таким внешним номером уже есть.", "duplicate_payment")
    payer = _person(data.get("payer_id"))
    payer_name = (data.get("payer_name") or "").strip()
    if payer is None and not payer_name:
        raise validation_error({"payer_name": ["Укажите плательщика."]})
    paid_at = _paid_at(data.get("paid_at"))
    amount = money(data.get("amount"))
    try:
        with transaction.atomic():
            number = _next_number("payment", None, paid_at.year)
            payment = Payment.objects.create(
                number=f"P-{paid_at.year}-{number:06d}",
                company=acc.company,
                branch=acc.branch,
                account=acc,
                payer=payer,
                payer_name=payer_name,
                direction=data["direction"],
                method=data["method"],
                amount=amount,
                paid_at=paid_at,
                external_ref=ext,
                comment=(data.get("comment") or "")[:500],
                created_by=actor,
            )
            audit.log(
                "finance.payment_created", payment, actor, {"amount": str(amount), "number": payment.number}
            )
    except IntegrityError:
        raise conflict("Платёж с таким внешним номером уже есть.", "duplicate_payment")
    return payment


def _payment_locked(actor, pk):
    first = access.payments_for(actor).filter(pk=pk).values_list("pk", flat=True).first()
    return _need(_lock(Payment, first))


def update_payment(actor, pk, data):
    with transaction.atomic():
        p = _payment_locked(actor, pk)
        access.require(actor, "finance.payments.update", p.branch_id)
        if p.status != PaymentStatus.PENDING:
            raise conflict("Проведённый платёж изменить нельзя: используйте сторно.", "immutable_record")
        if "amount" in data:
            p.amount = money(data["amount"])
        if "method" in data:
            p.method = data["method"]
        if "paid_at" in data:
            p.paid_at = _paid_at(data["paid_at"])
        if "comment" in data:
            p.comment = (data["comment"] or "")[:500]
        if "payer_id" in data:
            p.payer = _person(data["payer_id"])
        if "payer_name" in data:
            p.payer_name = (data["payer_name"] or "").strip()
        p.save()
        audit.log("finance.payment_updated", p, actor)
    return p


def cancel_payment(actor, pk):
    with transaction.atomic():
        p = _payment_locked(actor, pk)
        access.require(actor, "finance.payments.update", p.branch_id)
        if p.status != PaymentStatus.PENDING:
            raise conflict("Отменить можно только непроведённый платёж.", "invalid_state")
        p.status = PaymentStatus.CANCELLED
        p.save(update_fields=["status", "updated_at"])
        audit.log("finance.payment_cancelled", p, actor)
    return p


def _allocate(actor, payment, items):
    """Распределение под блокировкой платежа (уже взята вызывающим) и счетов; не больше суммы платежа и остатка счёта."""
    if not items:
        raise validation_error({"allocations": ["Укажите хотя бы одно распределение."]})
    wanted = {}
    for i, item in enumerate(items):
        iid = item.get("invoice_id")
        if iid in wanted:
            raise validation_error({f"allocations.{i}.invoice_id": ["Счёт указан дважды."]})
        wanted[iid] = money(item.get("amount"), f"allocations.{i}.amount")
    ids = sorted(wanted, key=str)
    invoices = {
        str(inv.pk): inv
        for inv in Invoice.objects.select_for_update(of=("self",)).filter(pk__in=ids).order_by("pk")
    }
    ctx = access.get_access_context(actor)
    new_total = ZERO
    wanted_direction = "outgoing" if payment.direction == "incoming" else "incoming"
    for i, iid in enumerate(ids):
        inv = invoices.get(str(iid))
        path = f"allocations.{i}.invoice_id"
        if inv is None or not ctx.has_perm_in("finance.invoices.view", branch_id=inv.branch_id):
            raise validation_error({path: ["Счёт не найден."]})
        access.require(actor, "finance.payments.update", inv.branch_id)  # право и в филиале счёта
        if inv.company_id != payment.company_id or inv.direction != wanted_direction:
            raise validation_error({path: ["Счёт не подходит к платежу (компания или направление)."]})
        if inv.status not in OPEN_INVOICE:
            raise conflict("Счёт не ожидает оплаты.", "invoice_not_open", {path: ["Счёт не ожидает оплаты."]})
        amount = wanted[iid]
        if amount > _outstanding(inv):
            raise conflict(
                "Распределение превышает остаток по счёту.",
                "over_allocation",
                {f"allocations.{i}.amount": ["Больше остатка по счёту."]},
            )
        new_total += amount
    if _allocated(payment) + new_total > payment.amount:
        raise conflict(
            "Распределения превышают сумму платежа.",
            "over_allocation",
            {"allocations": ["Больше суммы платежа."]},
        )
    result = []
    for iid in ids:
        inv = invoices[str(iid)]
        row = PaymentAllocation.objects.create(
            payment=payment, invoice=inv, amount=wanted[iid], created_by=actor
        )
        _refresh_invoice(inv)
        result.append(row)
    audit.log(
        "finance.payment_allocated",
        payment,
        actor,
        {"invoices": [str(i) for i in ids], "amount": str(new_total)},
    )
    return result


def _post_locked(actor, p, category_id=None):
    """Проведение платежа под блокировкой (права проверил вызывающий): одна проводка, статус posted."""
    if p.status != PaymentStatus.PENDING:
        raise conflict("Платёж уже проведён или отменён.", "invalid_state")
    if not p.account.is_active:
        raise conflict("Счёт закрыт для операций.", "account_inactive")
    direction = Direction.IN if p.direction == "incoming" else Direction.OUT
    cat = _category_for(direction, category_id)
    try:
        with transaction.atomic():
            tx = Transaction.objects.create(
                company_id=p.company_id,
                branch_id=p.branch_id,
                account_id=p.account_id,
                direction=direction,
                amount=p.amount,
                occurred_on=timezone.localtime(p.paid_at).date(),
                category=cat,
                payment=p,
                description=f"Платёж {p.number}",
                created_by=actor,
            )
    except IntegrityError:
        raise conflict("Платёж уже проведён.", "invalid_state")
    _mark_posted(tx, actor)
    p.status, p.posted_by, p.posted_at = PaymentStatus.POSTED, actor, timezone.now()
    p.save(update_fields=["status", "posted_by", "posted_at", "updated_at"])
    audit.log("finance.payment_posted", p, actor, {"amount": str(p.amount), "number": p.number})
    platform_events.publish(
        "finance.payment.posted",
        {"payment_id": str(p.pk), "amount": str(p.amount), "direction": p.direction},
        aggregate_type="payment",
        aggregate_id=p.pk,
    )
    return p


def post_payment(actor, pk, allocations=None, category_id=None):
    with transaction.atomic():
        p = _payment_locked(actor, pk)
        access.require(actor, "finance.payments.approve", p.branch_id)
        _post_locked(actor, p, category_id)
        if allocations:
            _allocate(actor, p, allocations)
    return p


def allocate_payment(actor, pk, items):
    with transaction.atomic():
        p = _payment_locked(actor, pk)
        access.require(actor, "finance.payments.update", p.branch_id)
        if p.status != PaymentStatus.POSTED:
            raise conflict("Распределять можно только проведённый платёж.", "invalid_state")
        _allocate(actor, p, items)
    return p


def reverse_payment(actor, pk, reason):
    reason = (reason or "").strip()
    if not reason:
        raise validation_error({"reason": ["Укажите причину."]})
    with transaction.atomic():
        p = _payment_locked(actor, pk)
        access.require(actor, "finance.payments.approve", p.branch_id)
        if p.status == PaymentStatus.REVERSED:
            raise conflict("Платёж уже сторнирован.", "already_reversed")
        if p.status != PaymentStatus.POSTED:
            raise conflict("Сторнируются только проведённые платежи.", "invalid_state")
        from .edu_services import before_payment_reversal

        before_payment_reversal(actor, p)
        tx = Transaction.objects.select_for_update(of=("self",)).get(payment=p, reversal_of__isnull=True)
        _reverse_one(tx, actor, f"{p.number}: {reason}")
        now = timezone.now()
        p.status = PaymentStatus.REVERSED
        p.save(update_fields=["status", "updated_at"])
        active = list(
            p.allocations.select_for_update().filter(reversed_at__isnull=True).order_by("invoice_id")
        )
        invoices = {
            inv.pk: inv
            for inv in Invoice.objects.select_for_update(of=("self",))
            .filter(pk__in=[a.invoice_id for a in active])
            .order_by("pk")
        }
        for a in active:
            a.reversed_at = now
            a.save(update_fields=["reversed_at"])
        for inv in invoices.values():
            _refresh_invoice(inv)
        audit.log("finance.payment_reversed", p, actor, {"reason": reason})
        platform_events.publish(
            "finance.payment.reversed",
            {"payment_id": str(p.pk), "amount": str(p.amount)},
            aggregate_type="payment",
            aggregate_id=p.pk,
        )
    return p


# ================================================================== счета
def _line_enrollment(actor, enrollment_id, branch_id, student_id, index):
    """Зачисление строки: существует, видно пользователю, из филиала (и студента) счёта; иначе 400, не 500."""
    if not enrollment_id:
        return None
    path = f"lines.{index}.enrollment_id"
    found = (
        access.enrollments_for(actor, "finance.invoices.create")
        .filter(pk=enrollment_id)
        .select_related("student")
        .first()
        if actor is not None
        else None
    )
    if found is None or (branch_id and found.student.branch_id != branch_id):
        raise validation_error({path: ["Зачисление не найдено."]})
    if student_id and found.student_id != student_id:
        raise validation_error({path: ["Зачисление относится к другому студенту."]})
    return found.pk


def _build_lines(raw, actor=None, branch_id=None, student_id=None):
    if not raw:
        raise validation_error({"lines": ["Добавьте хотя бы одну строку."]})
    lines, total = [], ZERO
    for i, ln in enumerate(raw):
        title = (ln.get("title") or "").strip()
        if not title:
            raise validation_error({f"lines.{i}.title": ["Укажите наименование."]})
        try:
            qty = Decimal(str(ln.get("quantity", 1)))
        except Exception:  # noqa: BLE001
            raise validation_error({f"lines.{i}.quantity": ["Некорректное количество."]})
        if not qty.is_finite() or qty <= 0 or qty != qty.quantize(Decimal("0.001")):
            raise validation_error({f"lines.{i}.quantity": ["Количество больше нуля, до трёх знаков."]})
        unit = money(ln.get("unit_price"), f"lines.{i}.unit_price", allow_zero=True)
        discount = money(ln.get("discount", "0"), f"lines.{i}.discount", allow_zero=True)
        amount = q2(qty * unit - discount)
        if amount < 0:
            raise validation_error({f"lines.{i}.discount": ["Скидка больше суммы строки."]})
        cat = _category_for("in", ln.get("category_id")) if ln.get("category_id") else None
        enrollment_id = _line_enrollment(actor, ln.get("enrollment_id"), branch_id, student_id, i)
        lines.append(
            dict(
                title=title[:255],
                quantity=qty,
                unit_price=unit,
                discount=discount,
                amount=amount,
                category=cat,
                enrollment_id=enrollment_id,
            )
        )
        total += amount
    return lines, q2(total)


def _invoice_locked(actor, pk):
    first = access.invoices_for(actor).filter(pk=pk).values_list("pk", flat=True).first()
    return _need(_lock(Invoice, first))


def _invoice_party(data, student):
    person = _person(data.get("person_id"), "person_id") or (student.person if student else None)
    party = (data.get("party_name") or "").strip()
    if person is None and not party:
        raise validation_error({"person_id": ["Укажите лицо или наименование контрагента."]})
    return person, party


def _student(actor, student_id):
    if not student_id:
        return None
    student = (
        access.students_for(actor, "finance.invoices.create")
        .filter(pk=student_id)
        .select_related("person")
        .first()
    )
    if student is None:
        raise validation_error({"student_id": ["Студент не найден."]})
    return student


def create_invoice(actor, data, *, _lines=None, _issue=False):
    company = _company(data.get("company_id"))
    student = _student(actor, data.get("student_id"))
    branch_id = data.get("branch_id") or (student.branch_id if student else None)
    branch = _branch_for(company, branch_id)
    access.require(actor, "finance.invoices.create", branch.pk if branch else None)
    person, party = _invoice_party(data, student)
    lines, total = (
        _lines
        if _lines
        else _build_lines(
            data.get("lines"), actor, branch.pk if branch else None, student.pk if student else None
        )
    )
    if total <= 0:
        raise validation_error({"lines": ["Сумма счёта должна быть больше нуля."]})
    with transaction.atomic():
        inv = Invoice.objects.create(
            company=company,
            branch=branch,
            direction=data.get("direction", "outgoing"),
            person=person,
            party_name=party,
            student=student,
            due_on=data["due_on"],
            total=total,
            created_by=actor,
        )
        InvoiceLine.objects.bulk_create(InvoiceLine(invoice=inv, **ln) for ln in lines)
        audit.log("finance.invoice_created", inv, actor, {"total": str(total)})
    return inv


def update_invoice(actor, pk, data):
    with transaction.atomic():
        inv = _invoice_locked(actor, pk)
        access.require(actor, "finance.invoices.update", inv.branch_id)
        if inv.status != InvoiceStatus.DRAFT:
            raise conflict("Выставленный счёт не редактируется.", "immutable_record")
        if "due_on" in data:
            inv.due_on = data["due_on"]
        if "party_name" in data:
            inv.party_name = (data["party_name"] or "").strip()
        if "person_id" in data:
            inv.person = _person(data["person_id"], "person_id")
        if "lines" in data:
            lines, total = _build_lines(data["lines"], actor, inv.branch_id, inv.student_id)
            if total <= 0:
                raise validation_error({"lines": ["Сумма счёта должна быть больше нуля."]})
            inv.lines.all().delete()
            InvoiceLine.objects.bulk_create(InvoiceLine(invoice=inv, **ln) for ln in lines)
            inv.total = total
        inv.save()
        audit.log("finance.invoice_updated", inv, actor)
    return inv


def _issue_locked(inv, actor):
    today = _today()
    if inv.due_on < today:
        raise validation_error({"due_on": ["Срок оплаты не может быть в прошлом."]})
    number = _next_number("invoice", inv.company, today.year)
    inv.number = f"INV-{today.year}-{number:06d}"
    inv.issued_on = today
    inv.status = InvoiceStatus.ISSUED
    inv.save(update_fields=["number", "issued_on", "status", "updated_at"])
    audit.log("finance.invoice_issued", inv, actor, {"number": inv.number, "total": str(inv.total)})
    platform_events.publish(
        "finance.invoice.issued",
        {"invoice_id": str(inv.pk), "number": inv.number, "total": str(inv.total)},
        aggregate_type="invoice",
        aggregate_id=inv.pk,
    )


def issue_invoice(actor, pk):
    with transaction.atomic():
        inv = _invoice_locked(actor, pk)
        access.require(actor, "finance.invoices.update", inv.branch_id)
        if inv.status != InvoiceStatus.DRAFT:
            raise conflict("Счёт уже выставлен.", "invalid_state")
        _issue_locked(inv, actor)
    return inv


def void_invoice(actor, pk, reason):
    reason = (reason or "").strip()
    if not reason:
        raise validation_error({"reason": ["Укажите причину."]})
    with transaction.atomic():
        inv = _invoice_locked(actor, pk)
        access.require(actor, "finance.invoices.approve", inv.branch_id)
        if inv.status == InvoiceStatus.VOID:
            raise conflict("Счёт уже аннулирован.", "invalid_state")
        if inv.status == InvoiceStatus.PAID or inv.allocations.filter(reversed_at__isnull=True).exists():
            raise conflict("По счёту есть платежи: сначала сторнируйте их.", "invoice_has_payments")
        inv.status, inv.void_reason = InvoiceStatus.VOID, reason[:500]
        inv.save(update_fields=["status", "void_reason", "updated_at"])
        audit.log("finance.invoice_voided", inv, actor, {"reason": reason})
    return inv


def archive_invoice(actor, pk):
    with transaction.atomic():
        inv = _invoice_locked(actor, pk)
        access.require(actor, "finance.invoices.archive", inv.branch_id)
        if inv.status != InvoiceStatus.DRAFT:
            raise conflict(
                "В архив убирается только черновик; выставленный счёт аннулируется.", "invalid_state"
            )
        inv.soft_delete(actor)
        audit.log("finance.invoice_archived", inv, actor)
    return inv


def mark_overdue():
    """Beat: просроченные выставленные счета получают статус overdue (идемпотентно)."""
    return Invoice.objects.filter(
        status__in=[InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID], due_on__lt=_today()
    ).update(status=InvoiceStatus.OVERDUE)


# ===================================================== EDU-17: оплаты студентов
def _add_months(d, n):
    month = d.month - 1 + n
    year, month = d.year + month // 12, month % 12 + 1
    last = [
        31,
        29 if year % 4 == 0 and (year % 100 or year % 400 == 0) else 28,
        31,
        30,
        31,
        30,
        31,
        31,
        30,
        31,
        30,
        31,
    ][month - 1]
    return dt.date(year, month, min(d.day, last))


def create_charge_schedule(actor, enrollment_id, installments, first_due_on):
    """Начисления по зачислению: цена делится на `installments` счетов с ежемесячными сроками. Повтор - 409."""
    from apps.education.models import Enrollment, EnrollmentStatus

    if not isinstance(installments, int) or not 1 <= installments <= 12:
        raise validation_error({"installments": ["От 1 до 12 платежей."]})
    with transaction.atomic():
        found = (
            access.enrollments_for(actor, "education.student_payments.create")
            .filter(pk=enrollment_id)
            .values_list("pk", flat=True)
            .first()
        )
        enrollment = _need(
            Enrollment.objects.select_for_update(of=("self",))
            .select_related("student__person", "student__branch__company", "group")
            .filter(pk=found)
            .first()
        )
        branch = enrollment.student.branch
        access.require(actor, "education.student_payments.create", branch.pk)
        if enrollment.status != EnrollmentStatus.ACTIVE:
            raise conflict("График создаётся только для действующего зачисления.", "invalid_state")
        if enrollment.price <= 0:
            raise validation_error({"enrollment_id": ["У зачисления нулевая цена: начислять нечего."]})
        if InvoiceLine.objects.filter(enrollment=enrollment).exists():
            raise conflict("График по этому зачислению уже создан.", "schedule_exists")
        if first_due_on < _today():
            raise validation_error({"first_due_on": ["Срок первого платежа не может быть в прошлом."]})
        from .edu_services import approved_unscheduled_total

        discounts = approved_unscheduled_total(enrollment)
        net_price = q2(enrollment.price - discounts)
        if net_price <= 0:
            raise validation_error({"enrollment_id": ["С учётом скидок начислять нечего."]})
        base = q2(net_price / installments)
        if base <= 0:
            raise validation_error({"installments": ["Слишком много платежей для такой суммы."]})
        invoices = []
        for n in range(installments):
            amount = base if n < installments - 1 else q2(net_price - base * (installments - 1))
            title = f"Обучение: {enrollment.group.name} ({n + 1}/{installments})"
            inv = Invoice.objects.create(
                company=branch.company,
                branch=branch,
                direction="outgoing",
                person=enrollment.student.person,
                student=enrollment.student,
                due_on=_add_months(first_due_on, n),
                total=amount,
                created_by=actor,
            )
            InvoiceLine.objects.create(
                invoice=inv,
                title=title,
                quantity=1,
                unit_price=amount,
                discount=ZERO,
                amount=amount,
                enrollment=enrollment,
            )
            audit.log("finance.invoice_created", inv, actor, {"total": str(amount)})
            _issue_locked(inv, actor)
            invoices.append(inv)
        if discounts:
            from .models import Discount, DiscountStatus

            for d in Discount.objects.select_for_update().filter(
                enrollment=enrollment, status=DiscountStatus.APPROVED
            ):
                d.applied_amount = d.amount
                d.save(update_fields=["applied_amount", "updated_at"])
        audit.log(
            "finance.schedule_created",
            enrollment,
            actor,
            {"installments": installments, "total": str(net_price), "discounts": str(discounts)},
            object_type="finance",
        )
    return invoices


def _student_refunded(student):
    from .models import Refund, RefundStatus

    return (
        Refund.objects.filter(enrollment__student=student, status=RefundStatus.PAID).aggregate(
            t=Sum("amount")
        )["t"]
        or ZERO
    )


def student_balance(actor, student_id):
    student = _need(
        access.students_for(actor, "education.student_payments.view")
        .filter(pk=student_id)
        .select_related("person")
        .first()
    )
    invoices = list(
        Invoice.objects.filter(student=student)
        .select_related("person")
        .exclude(status__in=[InvoiceStatus.DRAFT, InvoiceStatus.VOID])
        .order_by("due_on", "number")
    )
    charged = q2(sum((i.total for i in invoices), ZERO))
    paid = q2(sum((i.paid_total for i in invoices), ZERO))
    overdue = q2(sum((i.total - i.paid_total for i in invoices if i.status == InvoiceStatus.OVERDUE), ZERO))
    return (
        student,
        invoices,
        {
            "charged": charged,
            "paid": paid,
            "debt": q2(charged - paid),
            "overdue_debt": overdue,
            "refunded": q2(_student_refunded(student)),
        },
    )
