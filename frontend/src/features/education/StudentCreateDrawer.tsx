import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { AlertTriangle } from "lucide-react";
import { educationApi } from "@/api/education";
import { isApiError } from "@/api/errors";
import { Button } from "@/components/ui/button";
import { Drawer } from "@/components/ui/drawer";
import { Field, Input, Select, Textarea } from "@/components/ui/form";
import { applyApiErrors } from "@/lib/form";
import { useBranches } from "./common";
import { t } from "@/i18n";

const schema = z.object({
  branch_id: z.string().min(1, t("validation.required")),
  last_name: z.string().trim().min(1, t("validation.required")).max(100),
  first_name: z.string().trim().min(1, t("validation.required")).max(100),
  middle_name: z.string().trim().max(100),
  birth_date: z.string(),
  phone: z.string().trim().max(32),
  source: z.string().trim().max(150),
  note: z.string().trim(),
});
type Values = z.infer<typeof schema>;

/** Регистрация студента. 409 possible_duplicate — предупреждение и повтор с force. */
export function StudentCreateDrawer({ open, onOpenChange }: { open: boolean; onOpenChange: (o: boolean) => void }) {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const branches = useBranches();
  const [duplicate, setDuplicate] = useState(false);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    values: { branch_id: branches.data?.length === 1 ? branches.data[0].id : "", last_name: "", first_name: "", middle_name: "", birth_date: "", phone: "", source: "", note: "" },
  });

  const submit = (force: boolean) =>
    handleSubmit(async (v) => {
      try {
        const student = await educationApi.createStudent({
          branch_id: v.branch_id,
          person: {
            last_name: v.last_name,
            first_name: v.first_name,
            middle_name: v.middle_name || undefined,
            birth_date: v.birth_date || null,
            contacts: v.phone ? [{ kind: "phone", value: v.phone, is_primary: true }] : [],
          },
          source: v.source || undefined,
          note: v.note || undefined,
          force,
        });
        toast.success(t("edu.student.created"));
        void qc.invalidateQueries({ queryKey: ["students"] });
        setDuplicate(false);
        onOpenChange(false);
        navigate(`/education/students/student/${student.id}`);
      } catch (e) {
        if (isApiError(e) && e.code === "possible_duplicate") return setDuplicate(true);
        if (isApiError(e) && e.code === "person_already_student") return void toast.error(t("edu.student.already_student"));
        applyApiErrors<Values>(e, setError);
      }
    })();

  return (
    <Drawer
      open={open}
      onOpenChange={(o) => {
        if (!o) setDuplicate(false);
        onOpenChange(o);
      }}
      title={t("edu.students.register_title")}
      onSubmit={(e) => {
        e.preventDefault();
        void submit(false);
      }}
      submitLabel={t("edu.students.register")}
      submitting={isSubmitting}
    >
      <div className="space-y-4">
        {duplicate && (
          <div role="alert" className="space-y-2 rounded-2xl border border-warning/40 bg-warning/10 p-4 text-sm">
            <p className="flex items-center gap-2 font-medium">
              <AlertTriangle className="size-4 shrink-0 text-warning" aria-hidden />
              {t("edu.student.duplicate_title")}
            </p>
            <p className="text-muted-foreground">{t("edu.student.duplicate_hint")}</p>
            <Button variant="outline" size="sm" loading={isSubmitting} onClick={() => void submit(true)}>
              {t("edu.student.create_anyway")}
            </Button>
          </div>
        )}
        <Field label={t("edu.branch")} required error={errors.branch_id?.message}>
          {(p) => (
            <Select {...p} {...register("branch_id")}>
              <option value="">—</option>
              {branches.data?.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label={t("edu.student.last_name")} required error={errors.last_name?.message}>
          {(p) => <Input {...p} {...register("last_name")} autoComplete="off" />}
        </Field>
        <Field label={t("edu.student.first_name")} required error={errors.first_name?.message}>
          {(p) => <Input {...p} {...register("first_name")} autoComplete="off" />}
        </Field>
        <Field label={t("edu.student.middle_name")} error={errors.middle_name?.message}>
          {(p) => <Input {...p} {...register("middle_name")} autoComplete="off" />}
        </Field>
        <Field label={t("edu.student.birth_date")} error={errors.birth_date?.message}>
          {(p) => <Input {...p} type="date" {...register("birth_date")} />}
        </Field>
        <Field label={t("edu.student.phone")} error={errors.phone?.message}>
          {(p) => <Input {...p} type="tel" inputMode="tel" placeholder="+996…" {...register("phone")} />}
        </Field>
        <Field label={t("edu.student.source")} error={errors.source?.message}>
          {(p) => <Input {...p} {...register("source")} />}
        </Field>
        <Field label={t("edu.student.note")} error={errors.note?.message}>
          {(p) => <Textarea {...p} {...register("note")} />}
        </Field>
      </div>
    </Drawer>
  );
}
