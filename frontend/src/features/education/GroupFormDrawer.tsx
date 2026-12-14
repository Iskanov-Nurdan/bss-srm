import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { educationApi, type EduGroup } from "@/api/education";
import { Drawer } from "@/components/ui/drawer";
import { Field, Input, Select } from "@/components/ui/form";
import { applyApiErrors } from "@/lib/form";
import { useBranches } from "./common";
import { t } from "@/i18n";

const schema = z.object({
  name: z.string().trim().min(1, t("validation.required")).max(150),
  course_id: z.string(),
  branch_id: z.string(),
  capacity: z.string().refine((v) => v === "" || (/^\d+$/.test(v) && Number(v) >= 1), t("validation.required")),
  start_date: z.string(),
  end_date: z.string(),
});
type Values = z.infer<typeof schema>;

export function GroupFormDrawer({ group, open, onOpenChange }: { group: EduGroup | null; open: boolean; onOpenChange: (o: boolean) => void }) {
  const qc = useQueryClient();
  const branches = useBranches();
  const courses = useQuery({ queryKey: ["courses", "active"], queryFn: () => educationApi.courses({ active: 1, page_size: 100 }), enabled: open && !group });
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    values: {
      name: group?.name ?? "",
      course_id: group?.course.id ?? "",
      branch_id: group?.branch.id ?? (branches.data?.length === 1 ? branches.data[0].id : ""),
      capacity: group ? String(group.capacity) : "",
      start_date: group?.start_date ?? "",
      end_date: group?.end_date ?? "",
    },
  });
  const onSubmit = async (v: Values) => {
    if (!group && (!v.course_id || !v.branch_id)) {
      if (!v.course_id) setError("course_id", { message: t("validation.required") });
      if (!v.branch_id) setError("branch_id", { message: t("validation.required") });
      return;
    }
    const common = { name: v.name, capacity: v.capacity ? Number(v.capacity) : undefined, start_date: v.start_date || null, end_date: v.end_date || null };
    try {
      if (group) await educationApi.patchGroup(group.id, common);
      else await educationApi.createGroup({ ...common, course_id: v.course_id, branch_id: v.branch_id });
      toast.success(t("edu.group.saved"));
      void qc.invalidateQueries({ queryKey: ["groups"] });
      void qc.invalidateQueries({ queryKey: ["group", group?.id] });
      onOpenChange(false);
    } catch (e) {
      applyApiErrors<Values>(e, setError);
    }
  };
  return (
    <Drawer open={open} onOpenChange={onOpenChange} title={group ? t("edu.groups.edit") : t("edu.groups.create")} onSubmit={handleSubmit(onSubmit)} submitting={isSubmitting}>
      <div className="space-y-4">
        <Field label={t("edu.group.name")} required error={errors.name?.message}>
          {(p) => <Input {...p} {...register("name")} />}
        </Field>
        {!group && (
          <>
            <Field label={t("edu.group.course")} required error={errors.course_id?.message}>
              {(p) => (
                <Select {...p} {...register("course_id")}>
                  <option value="">—</option>
                  {courses.data?.results.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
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
          </>
        )}
        <Field label={t("edu.group.capacity")} error={errors.capacity?.message}>
          {(p) => <Input {...p} type="number" inputMode="numeric" min={1} {...register("capacity")} />}
        </Field>
        <Field label={t("edu.group.start")} error={errors.start_date?.message}>
          {(p) => <Input {...p} type="date" {...register("start_date")} />}
        </Field>
        <Field label={t("edu.group.end")} error={errors.end_date?.message}>
          {(p) => <Input {...p} type="date" {...register("end_date")} />}
        </Field>
      </div>
    </Drawer>
  );
}
