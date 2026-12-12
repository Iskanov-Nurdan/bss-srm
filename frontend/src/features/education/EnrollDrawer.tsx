import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { educationApi, type StudentDetail } from "@/api/education";
import { isApiError } from "@/api/errors";
import { Drawer } from "@/components/ui/drawer";
import { Field, Input, Select, Textarea } from "@/components/ui/form";
import { applyApiErrors } from "@/lib/form";
import { useEduCan } from "./common";
import { t } from "@/i18n";

const schema = z.object({
  group_id: z.string().min(1, t("validation.required")),
  start_date: z.string(),
  price: z.string().refine((v) => v === "" || (!Number.isNaN(Number(v)) && Number(v) >= 0), t("validation.required")),
  note: z.string().trim().max(500),
});
type Values = z.infer<typeof schema>;

const ERRORS = ["group_full", "group_closed", "student_not_enrollable", "already_enrolled"] as const;

/** Зачисление студента: группы его филиала, в наборе или идущие, со свободными местами. */
export function EnrollDrawer({ student, open, onOpenChange }: { student: StudentDetail; open: boolean; onOpenChange: (o: boolean) => void }) {
  const qc = useQueryClient();
  const canPrice = useEduCan().setPrice;
  const groups = useQuery({
    queryKey: ["groups", "enrollable", student.branch.id],
    queryFn: () => educationApi.groups({ branch: student.branch.id, page_size: 100 }),
    enabled: open,
  });
  const options = (groups.data?.results ?? []).filter((g) => (g.status === "planned" || g.status === "active") && g.free > 0);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<Values>({ resolver: zodResolver(schema), values: { group_id: "", start_date: "", price: "", note: "" } });

  const onSubmit = async (v: Values) => {
    try {
      await educationApi.enroll({
        student_id: student.id,
        group_id: v.group_id,
        start_date: v.start_date || undefined,
        price: canPrice && v.price !== "" ? v.price : undefined,
        note: v.note || undefined,
      });
      toast.success(t("edu.enroll_done"));
      void qc.invalidateQueries({ queryKey: ["student", student.id] });
      void qc.invalidateQueries({ queryKey: ["students"] });
      void qc.invalidateQueries({ queryKey: ["groups"] });
      onOpenChange(false);
    } catch (e) {
      const known = isApiError(e) && ERRORS.find((c) => c === e.code);
      if (known) return void toast.error(t(`edu.enroll_err.${known}`));
      applyApiErrors<Values>(e, setError);
    }
  };

  return (
    <Drawer open={open} onOpenChange={onOpenChange} title={t("edu.enroll_title")} description={student.full_name} onSubmit={handleSubmit(onSubmit)} submitLabel={t("edu.enroll")} submitting={isSubmitting}>
      <div className="space-y-4">
        <Field label={t("edu.enroll_group")} required error={errors.group_id?.message} hint={!groups.isLoading && options.length === 0 ? t("edu.enroll_no_groups") : undefined}>
          {(p) => (
            <Select {...p} {...register("group_id")}>
              <option value="">{t("edu.enroll_group_pick")}</option>
              {options.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.name} · {g.course.name} ({g.free})
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label={t("edu.enroll_start")} error={errors.start_date?.message}>
          {(p) => <Input {...p} type="date" {...register("start_date")} />}
        </Field>
        {canPrice && (
          <Field label={t("edu.enroll_price")} hint={t("edu.enroll_price_hint")} error={errors.price?.message}>
            {(p) => <Input {...p} type="number" inputMode="decimal" min={0} step="0.01" {...register("price")} />}
          </Field>
        )}
        <Field label={t("edu.enroll_note")} error={errors.note?.message}>
          {(p) => <Textarea {...p} {...register("note")} />}
        </Field>
      </div>
    </Drawer>
  );
}
