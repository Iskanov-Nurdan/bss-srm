import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import { Plus } from "lucide-react";
import { educationApi } from "@/api/education";
import { LESSON_STATUSES, lessonsApi, type Lesson } from "@/api/lessons";
import { DataTable, type Column } from "@/components/DataTable";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/form";
import { PageHeader } from "@/components/ui/misc";
import { todayInTz, useOrgTz } from "@/lib/dates";
import { useCanAnywhere, useDocumentTitle, useUrlState } from "@/lib/hooks";
import { usePageAction } from "@/app/pageAction";
import { LessonBadge, lessonWhen, useLessonCan, useTeachers } from "./common";
import { LessonDrawer } from "./LessonDrawer";
import { t } from "@/i18n";

const shiftDays = (day: string, n: number) => new Date(Date.parse(`${day}T00:00:00Z`) + n * 86_400_000).toISOString().slice(0, 10);

export default function LessonsPage() {
  useDocumentTitle(t("nav.lessons"));
  const tz = useOrgTz();
  const navigate = useNavigate();
  const can = useLessonCan();
  const canGroups = useCanAnywhere("education.groups.view");
  // по умолчанию: неделя назад (неотмеченные) и две вперёд; «all» в URL - без ограничения
  const [defaults] = useState(() => ({
    from: shiftDays(todayInTz(tz), -7),
    to: shiftDays(todayInTz(tz), 14),
    group: "",
    teacher: "",
    status: "",
    page: "1",
  }));
  const url = useUrlState(defaults);
  const day = (k: "from" | "to") => (url.get(k) === "all" ? "" : url.get(k));
  const groups = useQuery({ queryKey: ["groups", "picker"], queryFn: () => educationApi.groups({ page_size: 100 }), enabled: canGroups });
  const teachers = useTeachers();
  const [creating, setCreating] = useState(false);
  const canCreate = can.create && can.teachers && canGroups;
  usePageAction(canCreate ? { icon: Plus, label: t("lesson.create"), onClick: () => setCreating(true) } : null);
  const page = Number(url.get("page")) || 1;
  const params = { date_from: day("from"), date_to: day("to"), group: url.get("group"), teacher: url.get("teacher"), status: url.get("status"), page, page_size: 25 };
  const q = useQuery({ queryKey: ["lessons", params], queryFn: () => lessonsApi.list(params), placeholderData: (p) => p });

  const columns: Column<Lesson>[] = [
    {
      id: "when",
      header: t("lesson.when"),
      primary: true,
      cell: (l) => (
        <Link to={`/education/lessons/lesson/${l.id}`} className="font-medium hover:text-primary hover:underline">
          {lessonWhen(l, tz)}
        </Link>
      ),
    },
    { id: "group", header: t("lesson.group"), cell: (l) => l.group.name },
    { id: "topic", header: t("lesson.topic"), cell: (l) => l.topic || "—" },
    { id: "teacher", header: t("lesson.teacher"), cell: (l) => l.teacher.full_name },
    { id: "room", header: t("lesson.room"), cell: (l) => l.room?.name ?? "—" },
    { id: "status", header: t("edu.status"), cell: (l) => <LessonBadge status={l.status} /> },
  ];

  return (
    <div>
      <PageHeader
        title={t("nav.lessons")}
        actions={
          canCreate && (
            <Button className="max-md:hidden!" onClick={() => setCreating(true)}>
              <Plus className="size-4" aria-hidden />
              {t("lesson.create")}
            </Button>
          )
        }
      />
      <DataTable
        label={t("nav.lessons")}
        rows={q.data?.results}
        getRowId={(l) => l.id}
        loading={q.isLoading}
        error={q.isError}
        onRetry={() => q.refetch()}
        emptyTitle={t("lesson.empty")}
        emptyDescription={t("common.empty_filtered")}
        toolbar={
          <>
            {(["from", "to"] as const).map((k) => (
              <label key={k} className="flex items-center gap-2 text-sm text-muted-foreground">
                {t(`lesson.period_${k}`)}
                <Input type="date" className="w-auto" value={day(k)} onChange={(e) => url.set({ [k]: e.target.value || "all" })} />
              </label>
            ))}
            {canGroups && (
              <Select aria-label={t("lesson.group")} className="w-auto" value={url.get("group")} onChange={(e) => url.set({ group: e.target.value })}>
                <option value="">{t("lesson.all_groups")}</option>
                {groups.data?.results.map((g) => (
                  <option key={g.id} value={g.id}>
                    {g.name}
                  </option>
                ))}
              </Select>
            )}
            {can.teachers && (
              <Select aria-label={t("lesson.teacher")} className="w-auto" value={url.get("teacher")} onChange={(e) => url.set({ teacher: e.target.value })}>
                <option value="">{t("lesson.all_teachers")}</option>
                {teachers.data?.results.map((x) => (
                  <option key={x.id} value={x.id}>
                    {x.full_name}
                  </option>
                ))}
              </Select>
            )}
            <Select aria-label={t("edu.status")} className="w-auto" value={url.get("status")} onChange={(e) => url.set({ status: e.target.value })}>
              <option value="">{t("edu.all_statuses")}</option>
              {LESSON_STATUSES.map((s) => (
                <option key={s} value={s}>
                  {t(`lesson.status.${s}`)}
                </option>
              ))}
            </Select>
          </>
        }
        columns={columns}
        pagination={q.data ? { page, pageSize: 25, count: q.data.count, onPage: (p) => url.set({ page: String(p) }, false) } : undefined}
      />
      {creating && (
        <LessonDrawer
          mode={{ kind: "create" }}
          onClose={() => setCreating(false)}
          onSaved={(l) => {
            setCreating(false);
            navigate(`/education/lessons/lesson/${l.id}`);
          }}
        />
      )}
    </div>
  );
}
