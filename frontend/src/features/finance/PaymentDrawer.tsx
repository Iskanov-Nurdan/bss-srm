import { useRef } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { financeApi, PAYMENT_METHODS, type Invoice, type Payment } from "@/api/finance";
import { useIdempotencyKey } from "@/api/idempotency";
import { Drawer } from "@/components/ui/drawer";
import { Field, Input, Select, Textarea } from "@/components/ui/form";
import { applyApiErrors } from "@/lib/form";
import { allocateOldest, useFinCan } from "./common";
import { t } from "@/i18n";

const schema = z.object({
  account_id: z.string().min(1, t("validation.required")),
  method: z.enum(PAYMENT_METHODS),
  amount: z
    .string()
    .regex(/^\d+([.,]\d{1,2})?$/, t("fin.pay.amount_invalid"))
    .refine((v) => Number(v.replace(",", ".")) > 0, t("fin.pay.amount_invalid")),
  external_ref: z.string().trim().max(100),
  comment: z.string().trim().max(500),
});
type Values = z.infer<typeof schema>;

interface Props {
  payerId: string;
  companyId: string;
  invoices: Invoice[];
  defaultAmount: string;
  open: boolean;
  onOpenChange: (o: boolean) => void;
  onDone: () => void;
}

/** Приём оплаты: регистрирует платёж, а при праве проведения сразу проводит и гасит счета по срокам. */
export function PaymentDrawer({
  payerId,
  companyId,
  invoices,
  defaultAmount,
  open,
  onOpenChange,
  onDone,
}: Props) {
  const can = useFinCan();
  const key = useIdempotencyKey();
  const submitting = useRef(false);
  const accounts = useQuery({
    queryKey: ["fin-accounts", companyId],
    queryFn: () => financeApi.accounts({ company: companyId, is_active: true, page_size: 100 }),
    enabled: open,
  });
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { account_id: "", method: "cash", amount: defaultAmount, external_ref: "", comment: "" },
  });

  const onSubmit = async (v: Values) => {
    if (submitting.current) return;
    submitting.current = true;
    const amount = v.amount.replace(",", ".");
    let payment: Payment;
    try {
      payment = await financeApi.createPayment(
        {
          account_id: v.account_id,
          direction: "incoming",
          method: v.method,
          amount,
          payer_id: payerId,
          external_ref: v.external_ref || undefined,
          comment: v.comment || undefined,
        },
        key.get(),
      );
      key.rotate();
    } catch (e) {
      applyApiErrors<Values>(e, setError);
      submitting.current = false;
      return;
    }
    // Платёж уже сохранён: ошибка проведения не должна приводить к повторной регистрации.
    if (can.postPayment) {
      try {
        await financeApi.postPayment(payment.id, allocateOldest(payment.amount, invoices, companyId));
        toast.success(t("fin.pay.posted"));
      } catch {
        toast.warning(t("fin.pay.saved_not_posted", { number: payment.number }));
      }
    } else {
      toast.success(t("fin.pay.pending", { number: payment.number }));
    }
    submitting.current = false;
    onDone();
    onOpenChange(false);
  };

  return (
    <Drawer
      open={open}
      onOpenChange={onOpenChange}
      title={t("fin.pay.title")}
      onSubmit={handleSubmit(onSubmit)}
      submitLabel={t("fin.pay.submit")}
      submitting={isSubmitting}
    >
      <div className="space-y-4">
        <Field
          label={t("fin.pay.account")}
          required
          error={errors.account_id?.message}
          hint={accounts.data?.results.length === 0 ? t("fin.pay.no_accounts") : undefined}
        >
          {(p) => (
            <Select {...p} {...register("account_id")}>
              <option value="">{t("fin.pay.account_pick")}</option>
              {accounts.data?.results.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label={t("fin.pay.method")} required error={errors.method?.message}>
          {(p) => (
            <Select {...p} {...register("method")}>
              {PAYMENT_METHODS.map((m) => (
                <option key={m} value={m}>
                  {t(`fin.method.${m}`)}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field
          label={t("fin.pay.amount")}
          required
          error={errors.amount?.message}
          hint={can.postPayment ? t("fin.pay.hint_post") : t("fin.pay.hint_pending")}
        >
          {(p) => <Input {...p} inputMode="decimal" {...register("amount")} />}
        </Field>
        <Field label={t("fin.pay.external_ref")} error={errors.external_ref?.message}>
          {(p) => <Input {...p} {...register("external_ref")} />}
        </Field>
        <Field label={t("fin.pay.comment")} error={errors.comment?.message}>
          {(p) => <Textarea {...p} {...register("comment")} />}
        </Field>
      </div>
    </Drawer>
  );
}
