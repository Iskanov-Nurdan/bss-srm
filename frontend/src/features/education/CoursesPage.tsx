import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus } from "lucide-react";
import { toast } from "sonner";
import { educationApi, type Course } from "@/api/education";
import { DataTable, type Column } from "@/components/DataTable";
import { ConfirmDialog } from "@/components/dialogs";
import { Button } from "@/components/ui/button";
import { Drawer } from "@/components/ui/drawer";
import { Checkbox, Field, Input, Textarea } from "@/components/ui/form";
import { Badge, PageHeader } from "@/components/ui/misc";
import { applyApiErrors, toastError } from "@/lib/form";
import { useDebouncedValue, useDocumentTitle, useUrlState } from "@/lib/hooks";
import { usePageAction } from "@/app/pageAction";
import { money, useEduCan } from "./common";
import { t } from "@/i18n";

const schema = z.object({
  name: z.string().trim().min(1, t("validation.required")).max(200),
  description: z.string().trim(),
  duration_hours: z.string().refine((v) => v === "" || (/^\d+$/.test(v) && Number(v) >= 1), t("validation.required")),
  base_price: z.string().refine((v) => v === "" || (!Number.isNaN(Number(v)) && Number(v) >= 0), t("validation.required")),
  is_active: z.boolean(),
});
type Values = z.infer<typeof schema>;

function CourseDrawer({ course, open, onOpenChange, onArchive }: { course: Course | null; open: boolean; onOpenChange: (o: boolean) => void; onArchive?: () => void }) {
  const qc = useQueryClient();
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    values: {
      name: course?.name ?? "",
      description: course?.description ?? "",
      duration_hours: course?.duration_hours ? String(course.duration_hours) : "",
      base_price: course ? String(course.base_price) : "",
      is_active: course?.is_active ?? true,
    },
  });
  const onSubmit = async (v: Values) => {
    const body = {
      name: v.name,
      description: v.description,
      duration_hours: v.duration_hours ? Number(v.duration_hours) : null,
      ...(v.base_price !== "" ? { base_price: v.base_price } : {}),
      is_active: v.is_active,
    };
    try {
      if (course) await educationApi.patchCourse(course.id, body);
      else await educationApi.createCourse(body);
      toast.success(t("common.saved"));
      void qc.invalidateQueries({ queryKey: ["courses"] });
      onOpenChange(false);
    } catch (e) {
      applyApiErrors<Values>(e, setError);
    }
  };
  return (
    <Drawer open={open} onOpenChange={onOpenChange} title={course ? t("edu.courses.edit") : t("edu.courses.create")} onSubmit={handleSubmit(onSubmit)} submitting={isSubmitting}>
      <div className="space-y-4">
        <Field label={t("edu.course.name")} required error={errors.name?.message}>
          {(p) => <Input {...p} {...register("name")} />}
        </Field>
        <Field label={t("edu.course.description")} error={errors.description?.message}>
          {(p) => <Textarea {...p} {...register("description")} />}
        </Field>
        <Field label={t("edu.course.hours")} error={errors.duration_hours?.message}>
          {(p) => <Input {...p} type="number" inputMode="numeric" min={1} {...register("duration_hours")} />}
        </Field>
        <Field label={t("edu.course.price")} error={errors.base_price?.message}>
          {(p) => <Input {...p} type="number" inputMode="decimal" min={0} step="0.01" {...register("base_price")} />}
        </Field>
        {course && (
          <label className="flex min-h-11 items-center gap-2 text-sm">
            <Checkbox {...register("is_active")} />
            {t("edu.course.active")}
          </label>
        )}
        {course && onArchive && (
          <Button variant="destructive" onClick={onArchive}>
            {t("edu.courses.archive_title")}
          </Button>
        )}
      </div>
    </Drawer>
  );
}

export default function CoursesPage() {
  useDocumentTitle(t("nav.courses"));
  const url = useUrlState({ search: "", page: "1" });
  const can = useEduCan();
  const qc = useQueryClient();
  const [editing, setEditing] = useState<Course | "new" | null>(null);
  const [archiving, setArchiving] = useState<Course | null>(null);
  usePageAction(can.manageCourses ? { icon: Plus, label: t("edu.courses.create"), onClick: () => setEditing("new") } : null);
  const [text, setText] = useState(url.get("search"));
  const search = useDebouncedValue(text, 300);
  const page = Number(url.get("page")) || 1;
  const params = { search: search || undefined, page, page_size: 25 };
  const q = useQuery({ queryKey: ["courses", params], queryFn: () => educationApi.courses(params), placeholderData: (p) => p });

  const columns: Column<Course>[] = [
    {
      id: "name",
      header: t("edu.course.name"),
      primary: true,
      cell: (c) => (
        <span className="flex flex-wrap items-center gap-2">
          <span className="font-medium">{c.name}</span>
          {!c.is_active && <Badge className="text-muted-foreground">{t("edu.course.inactive")}</Badge>}
        </span>
      ),
    },
    { id: "hours", header: t("edu.course.hours"), cell: (c) => c.duration_hours ?? "—" },
    { id: "price", header: t("edu.course.price"), cell: (c) => money(c.base_price) },
    {
      id: "actions",
      header: "",
      hideOnCard: !can.manageCourses,
      cell: (c) =>
        can.manageCourses && (
          <Button variant="ghost" size="icon" aria-label={t("common.edit")} onClick={() => setEditing(c)}>
            <Pencil className="size-4" aria-hidden />
          </Button>
        ),
    },
  ];

  return (
    <div>
      <PageHeader
        title={t("nav.courses")}
        actions={
          can.manageCourses && (
            <Button className="max-md:hidden!" onClick={() => setEditing("new")}>
              <Plus className="size-4" aria-hidden />
              {t("edu.courses.create")}
            </Button>
          )
        }
      />
      <DataTable
        label={t("nav.courses")}
        rows={q.data?.results}
        getRowId={(c) => c.id}
        loading={q.isLoading}
        error={q.isError}
        onRetry={() => q.refetch()}
        emptyTitle={t("edu.courses.empty")}
        toolbar={<Input type="search" aria-label={t("common.search")} placeholder={t("edu.courses.search")} className="max-w-xs min-w-48 flex-1" value={text} onChange={(e) => setText(e.target.value)} />}
        columns={columns}
        pagination={q.data ? { page, pageSize: 25, count: q.data.count, onPage: (p) => url.set({ page: String(p) }, false) } : undefined}
      />
      {can.manageCourses && (
        <>
          <CourseDrawer course={editing === "new" ? null : editing} open={!!editing} onOpenChange={(o) => !o && setEditing(null)} onArchive={editing && editing !== "new" ? () => setArchiving(editing) : undefined} />
          <ConfirmDialog
            open={!!archiving}
            onOpenChange={(o) => !o && setArchiving(null)}
            title={t("edu.courses.archive_title")}
            description={archiving?.name}
            destructive
            onConfirm={async () => {
              try {
                await educationApi.archiveCourse(archiving!.id);
                toast.success(t("edu.courses.archived"));
                void qc.invalidateQueries({ queryKey: ["courses"] });
                setArchiving(null);
                setEditing(null);
              } catch (e) {
                toastError(e);
              }
            }}
          />
        </>
      )}
    </div>
  );
}
