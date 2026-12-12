import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { educationApi } from "@/api/education";
import { lessonsApi, type Lesson } from "@/api/lessons";
import { Drawer } from "@/components/ui/drawer";
import { Field, Input, Select } from "@/components/ui/form";
import { formatDateTime, fromInputDateTime, useOrgTz } from "@/lib/dates";
import { applyApiErrors } from "@/lib/form";
import { useLessonCan, useRooms, useTeachers } from "./common";
import { t } from "@/i18n";

export type LessonDrawerMode = { kind: "create" } | { kind: "reschedule" | "substitute"; lesson: Lesson };

const schema = z.object({
  group_id: z.string(),
  date: z.string(),
  start: z.string(),
  end: z.string(),
  teacher_id: z.string(),
  room_id: z.string(),
  topic: z.string().max(255),
  reason: z.string().max(255),
});
type Values = z.infer<typeof schema>;

/** Разовое занятие, перенос и замена преподавателя/аудитории. Монтируется на время открытия. */
export function LessonDrawer({ mode, onClose, onSaved }: { mode: LessonDrawerMode; onClose: () => void; onSaved: (l: Lesson) => void }) {
  const tz = useOrgTz();
  const qc = useQueryClient();
  const can = useLessonCan();
  const lesson = mode.kind === "create" ? null : mode.lesson;
  const withTime = mode.kind !== "substitute";
  const withStaff = mode.kind === "create" || can.manage;
  const groups = useQuery({
    queryKey: ["groups", "picker"],
    queryFn: () => educationApi.groups({ page_size: 100 }),
    enabled: mode.kind === "create",
  });
  const group = useQuery({
    queryKey: ["group", lesson?.group.id],
    queryFn: () => educationApi.group(lesson!.group.id),
    enabled: !!lesson && withStaff,
  });
  const teachers = useTeachers(withStaff);
  const [initial] = useState<Values>(() => ({
    group_id: "",
    date: lesson ? formatDateTime(lesson.starts_at, tz, "yyyy-MM-dd") : "",
    start: lesson ? formatDateTime(lesson.starts_at, tz, "HH:mm") : "",
    end: lesson ? formatDateTime(lesson.ends_at, tz, "HH:mm") : "",
    teacher_id: lesson?.teacher.id ?? "",
    room_id: lesson?.room?.id ?? "",
    topic: "",
    reason: "",
  }));
  const {
    register,
    handleSubmit,
    setError,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<Values>({ resolver: zodResolver(schema), defaultValues: initial });
  const groupId = watch("group_id");
  const branchId = mode.kind === "create" ? groups.data?.results.find((g) => g.id === groupId)?.branch.id : group.data?.branch.id;
  const rooms = useRooms(branchId, withStaff);

  // текущие преподаватель и аудитория остаются в списке, даже если их нет на первой странице
  const teacherOptions = withCurrent(teachers.data?.results, lesson?.teacher && { id: lesson.teacher.id, name: lesson.teacher.full_name }, "full_name");
  const roomOptions = withCurrent(rooms.data?.results, lesson?.room, "name");

  const onSubmit = async (v: Values) => {
    const required: (keyof Values)[] = [
      ...(mode.kind === "create" ? (["group_id", "teacher_id"] as const) : []),
      ...(withTime ? (["date", "start", "end"] as const) : []),
    ];
    const missing = required.filter((k) => !v[k]);
    missing.forEach((k) => setError(k, { message: t("validation.required") }));
    if (missing.length) return;
    if (withTime && v.end <= v.start) {
      setError("end", { message: t("lesson.end_before_start") });
      return;
    }
    const starts_at = withTime ? fromInputDateTime(`${v.date}T${v.start}`, tz)! : "";
    const ends_at = withTime ? fromInputDateTime(`${v.date}T${v.end}`, tz)! : "";
    // при переносе и замене отправляем только то, что действительно изменили (смена преподавателя - замена)
    const staff = {
      ...(withStaff && v.teacher_id && v.teacher_id !== lesson?.teacher.id ? { teacher_id: v.teacher_id } : {}),
      ...(withStaff && v.room_id !== initial.room_id ? { room_id: v.room_id || null } : {}),
    };
    try {
      let saved: Lesson;
      if (mode.kind === "create")
        saved = await lessonsApi.create({ group_id: v.group_id, teacher_id: v.teacher_id, room_id: v.room_id || null, topic: v.topic.trim(), starts_at, ends_at });
      else if (mode.kind === "reschedule")
        saved = await lessonsApi.reschedule(mode.lesson.id, { starts_at, ends_at, reason: v.reason.trim(), ...staff });
      else saved = await lessonsApi.patch(mode.lesson.id, staff);
      toast.success(t("common.saved"));
      void qc.invalidateQueries({ queryKey: ["lessons"] });
      void qc.invalidateQueries({ queryKey: ["lesson"] });
      onSaved(saved);
    } catch (e) {
      applyApiErrors<Values>(e, setError);
    }
  };

  return (
    <Drawer open onOpenChange={(o) => !o && onClose()} title={t(`lesson.drawer.${mode.kind}`)} onSubmit={handleSubmit(onSubmit)} submitting={isSubmitting}>
      <div className="space-y-4">
        {mode.kind === "create" && (
          <Field label={t("lesson.group")} required error={errors.group_id?.message}>
            {(p) => (
              <Select {...p} {...register("group_id")}>
                <option value="">—</option>
                {groups.data?.results
                  .filter((g) => g.status === "planned" || g.status === "active")
                  .map((g) => (
                    <option key={g.id} value={g.id}>
                      {g.name}
                    </option>
                  ))}
              </Select>
            )}
          </Field>
        )}
        {withTime && (
          <>
            <Field label={t("lesson.date")} required error={errors.date?.message}>
              {(p) => <Input {...p} type="date" {...register("date")} />}
            </Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label={t("lesson.start")} required error={errors.start?.message}>
                {(p) => <Input {...p} type="time" {...register("start")} />}
              </Field>
              <Field label={t("lesson.end")} required error={errors.end?.message}>
                {(p) => <Input {...p} type="time" {...register("end")} />}
              </Field>
            </div>
          </>
        )}
        {withStaff && can.teachers && (
          <Field label={t("lesson.teacher")} required={mode.kind === "create"} error={errors.teacher_id?.message}>
            {(p) => (
              <Select {...p} {...register("teacher_id")} key={teacherOptions.length}>
                <option value="">—</option>
                {teacherOptions.map((o) => (
                  <option key={o.id} value={o.id}>
                    {o.label}
                  </option>
                ))}
              </Select>
            )}
          </Field>
        )}
        {withStaff && can.rooms && (
          <Field label={t("lesson.room")} error={errors.room_id?.message}>
            {(p) => (
              <Select {...p} {...register("room_id")} key={roomOptions.length}>
                <option value="">{t("lesson.no_room")}</option>
                {roomOptions.map((o) => (
                  <option key={o.id} value={o.id}>
                    {o.label}
                  </option>
                ))}
              </Select>
            )}
          </Field>
        )}
        {mode.kind === "create" && (
          <Field label={t("lesson.topic")} error={errors.topic?.message}>
            {(p) => <Input {...p} maxLength={255} {...register("topic")} />}
          </Field>
        )}
        {mode.kind === "reschedule" && (
          <Field label={t("lesson.reason")} error={errors.reason?.message}>
            {(p) => <Input {...p} maxLength={255} {...register("reason")} />}
          </Field>
        )}
      </div>
    </Drawer>
  );
}

function withCurrent<K extends string>(list: ({ id: string } & Record<K, string>)[] | undefined, current: { id: string; name: string } | null | undefined, field: K) {
  const options = (list ?? []).map((i) => ({ id: i.id, label: i[field] as string }));
  if (current && !options.some((o) => o.id === current.id)) options.unshift({ id: current.id, label: current.name });
  return options;
}
