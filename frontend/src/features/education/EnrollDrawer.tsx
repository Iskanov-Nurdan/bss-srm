import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { educationApi, type EduGroup, type StudentDetail } from "@/api/education";
import { isApiError } from "@/api/errors";
import { Drawer } from "@/components/ui/drawer";
import { Field, Input, Select, Textarea } from "@/components/ui/form";
import { applyApiErrors } from "@/lib/form";
import { useDebouncedValue } from "@/lib/hooks";
import { useEduCan } from "./common";
import { t } from "@/i18n";

const schema = z.object({
  student_id: z.string().min(1, t("validation.required")),
  group_id: z.string().min(1, t("validation.required")),
  start_date: z.string(),
  price: z.string().refine((v) => v === "" || (!Number.isNaN(Number(v)) && Number(v) >= 0), t("validation.required")),
  note: z.string().trim().max(500),
});
type Values = z.infer<typeof schema>;

const ERRORS = ["group_full", "group_closed", "student_not_enrollable", "already_enrolled"] as const;

type Props = { open: boolean; onOpenChange: (o: boolean) => void } & (
  | { student: StudentDetail; group?: never }
  | { group: EduGroup; student?: never; enrolledIds: string[] }
);

/**
 * Зачисление: из карточки студента выбирают группу его филиала (в наборе или идущую, с местами),
 * из карточки группы — абитуриента или действующего студента того же филиала.
 */
export function EnrollDrawer(props: Props) {
  const { open, onOpenChange, student, group } = props;
  const qc = useQueryClient();
  const canPrice = useEduCan().setPrice;
  const groups = useQuery({
    queryKey: ["groups", "enrollable", student?.branch.id],
    queryFn: () => educationApi.groups({ branch: student?.branch.id, page_size: 100 }),
    enabled: open && !!student,
  });
  const options = (groups.data?.results ?? []).filter((g) => (g.status === "planned" || g.status === "active") && g.free > 0);
  const [search, setSearch] = useState("");
  const term = useDebouncedValue(search.trim());
  const students = useQuery({
    queryKey: ["students", "enrollable", group?.branch.id, term],
    queryFn: () => educationApi.students({ branch: group?.branch.id, search: term || undefined, ordering: "name", page_size: 100 }),
    enabled: open && !!group,
  });
  const enrolled = props.group ? props.enrolledIds : [];
  const candidates = (students.data?.results ?? []).filter((s) => (s.status === "applicant" || s.status === "active") && !enrolled.includes(s.id));
  const {
    register,
    handleSubmit,
    setError,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<Values>({ resolver: zodResolver(schema), defaultValues: { student_id: student?.id ?? "", group_id: group?.id ?? "", start_date: "", price: "", note: "" } });
  const close = (o: boolean) => {
    if (!o) {
      reset();
      setSearch("");
    }
    onOpenChange(o);
  };

  const onSubmit = async (v: Values) => {
    try {
      await educationApi.enroll({
        student_id: v.student_id,
        group_id: v.group_id,
        start_date: v.start_date || undefined,
        price: canPrice && v.price !== "" ? v.price : undefined,
        note: v.note || undefined,
      });
      toast.success(t("edu.enroll_done"));
      void qc.invalidateQueries({ queryKey: ["student", v.student_id] });
      void qc.invalidateQueries({ queryKey: ["group", v.group_id] });
      void qc.invalidateQueries({ queryKey: ["group-students", v.group_id] });
      void qc.invalidateQueries({ queryKey: ["students"] });
      void qc.invalidateQueries({ queryKey: ["groups"] });
      close(false);
    } catch (e) {
      const known = isApiError(e) && ERRORS.find((c) => c === e.code);
      if (known) return void toast.error(t(`edu.enroll_err.${known}`));
      applyApiErrors<Values>(e, setError);
    }
  };

  return (
    <Drawer open={open} onOpenChange={close} title={t("edu.enroll_title")} description={student?.full_name ?? group?.name} onSubmit={handleSubmit(onSubmit)} submitLabel={t("edu.enroll")} submitting={isSubmitting}>
      <div className="space-y-4">
        {student ? (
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
        ) : (
          <>
            <Field label={t("edu.enroll_student_search")}>
              {(p) => <Input {...p} type="search" value={search} onChange={(e) => setSearch(e.target.value)} />}
            </Field>
            <Field label={t("edu.enroll_student")} required error={errors.student_id?.message} hint={students.isSuccess && candidates.length === 0 ? t("edu.enroll_no_students") : undefined}>
              {(p) => (
                <Select {...p} {...register("student_id")}>
                  <option value="">{t("edu.enroll_student_pick")}</option>
                  {candidates.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.full_name}
                      {s.phones[0] ? ` · ${s.phones[0]}` : ""}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
          </>
        )}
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
