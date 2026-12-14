import { useState, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import { toast } from "sonner";
import { isApiError } from "@/api/errors";
import { lessonsApi } from "@/api/lessons";
import { ConfirmDialog } from "@/components/dialogs";
import { Button } from "@/components/ui/button";
import { Card, ErrorState, PageHeader, PageLoader } from "@/components/ui/misc";
import { useOrgTz } from "@/lib/dates";
import { toastError } from "@/lib/form";
import { useCanAnywhere, useDocumentTitle } from "@/lib/hooks";
import { AttendancePanel } from "./AttendancePanel";
import { LessonBadge, lessonWhen, useLessonCan } from "./common";
import { LessonDrawer, type LessonDrawerMode } from "./LessonDrawer";
import { LessonTextDialog } from "./LessonTextDialog";
import { t } from "@/i18n";

type TextAction = "hold" | "cancel" | "topic";

export default function LessonDetailPage() {
  const { id = "" } = useParams();
  const tz = useOrgTz();
  const qc = useQueryClient();
  const navigate = useNavigate();
  const can = useLessonCan();
  const canGroup = useCanAnywhere("education.groups.view");
  const canAttendance = useCanAnywhere("education.attendance.view");
  const q = useQuery({ queryKey: ["lesson", id], queryFn: () => lessonsApi.get(id) });
  useDocumentTitle(q.data ? `${q.data.group.name} · ${lessonWhen(q.data, tz)}` : t("nav.lessons"));
  const [text, setText] = useState<TextAction | null>(null);
  const [drawer, setDrawer] = useState<LessonDrawerMode["kind"] | null>(null);
  const [archiving, setArchiving] = useState(false);

  if (q.isLoading) return <PageLoader />;
  if (q.isError || !q.data)
    return (
      <Card>
        <ErrorState message={isApiError(q.error) && q.error.status === 404 ? t("lesson.not_found") : undefined} onRetry={() => q.refetch()} />
      </Card>
    );
  const l = q.data;
  const planned = l.status === "planned";
  const started = new Date(l.starts_at).getTime() <= Date.now();
  const refresh = () => {
    void qc.invalidateQueries({ queryKey: ["lesson", id] });
    void qc.invalidateQueries({ queryKey: ["lessons"] });
  };

  const submitText = async (action: TextAction, value: string) => {
    try {
      if (action === "hold") await lessonsApi.hold(l.id, value);
      else if (action === "cancel") await lessonsApi.cancel(l.id, value);
      else await lessonsApi.patch(l.id, { topic: value });
      toast.success(t(action === "hold" ? "lesson.held_ok" : action === "cancel" ? "lesson.cancelled_ok" : "common.saved"));
      setText(null);
      refresh();
    } catch (e) {
      toastError(e);
      refresh();
    }
  };

  const archive = async () => {
    try {
      await lessonsApi.archive(l.id);
      toast.success(t("lesson.archived_ok"));
      void qc.invalidateQueries({ queryKey: ["lessons"] });
      navigate("/education/lessons", { replace: true });
    } catch (e) {
      toastError(e);
      setArchiving(false);
    }
  };

  const info: [string, ReactNode][] = [
    [t("lesson.topic"), l.topic || "—"],
    [t("lesson.teacher"), l.teacher.full_name],
    ...(l.substitute_for ? ([[t("lesson.substitute_for"), l.substitute_for.full_name]] as [string, ReactNode][]) : []),
    [t("lesson.room"), l.room?.name ?? t("lesson.no_room")],
    ...(l.cancel_reason ? ([[t("lesson.reason"), l.cancel_reason]] as [string, ReactNode][]) : []),
    ...(l.rescheduled_from_id
      ? ([[
          t("lesson.rescheduled_from"),
          <Link className="text-primary hover:underline" to={`/education/lessons/lesson/${l.rescheduled_from_id}`}>
            {t("lesson.open_original")}
          </Link>,
        ]] as [string, ReactNode][])
      : []),
  ];

  return (
    <div className="space-y-5">
      <Link to="/education/lessons" className="inline-flex min-h-11 items-center gap-1 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4" aria-hidden />
        {t("lesson.back")}
      </Link>
      <PageHeader
        title={lessonWhen(l, tz)}
        description={
          <span className="flex flex-wrap items-center gap-2">
            <LessonBadge status={l.status} />
            {canGroup ? (
              <Link className="hover:text-primary hover:underline" to={`/education/groups/group/${l.group.id}`}>
                {l.group.name}
              </Link>
            ) : (
              <span>{l.group.name}</span>
            )}
          </span>
        }
        actions={
          <>
            {can.update && planned && started && <Button onClick={() => setText("hold")}>{t("lesson.hold")}</Button>}
            {can.update && (planned || l.status === "held") && (
              <Button variant="outline" onClick={() => setText("topic")}>
                {t("lesson.edit_topic")}
              </Button>
            )}
            {can.update && can.manage && planned && (can.teachers || can.rooms) && (
              <Button variant="outline" onClick={() => setDrawer("substitute")}>
                {t("lesson.substitute")}
              </Button>
            )}
            {can.update && planned && (
              <Button variant="outline" onClick={() => setDrawer("reschedule")}>
                {t("lesson.reschedule")}
              </Button>
            )}
            {can.update && planned && (
              <Button variant="destructive" onClick={() => setText("cancel")}>
                {t("lesson.cancel")}
              </Button>
            )}
            {can.archive && planned && (
              <Button variant="ghost" onClick={() => setArchiving(true)}>
                {t("lesson.archive")}
              </Button>
            )}
          </>
        }
      />
      <Card className="p-5">
        <dl className="grid gap-3 text-sm sm:grid-cols-2">
          {info.map(([label, value]) => (
            <div key={label} className="min-w-0">
              <dt className="text-xs text-muted-foreground">{label}</dt>
              <dd className="break-words">{value}</dd>
            </div>
          ))}
        </dl>
      </Card>
      {canAttendance && (planned || l.status === "held") && <AttendancePanel key={l.id} lesson={l} />}
      {text && (
        <LessonTextDialog
          title={t(`lesson.${text === "topic" ? "edit_topic" : text}`)}
          label={t(text === "cancel" ? "lesson.reason" : "lesson.topic")}
          initial={text === "cancel" ? "" : l.topic}
          required={text !== "topic"}
          destructive={text === "cancel"}
          confirmLabel={t(text === "topic" ? "common.save" : `lesson.${text}`)}
          onClose={() => setText(null)}
          onSubmit={(v) => submitText(text, v)}
        />
      )}
      {drawer && drawer !== "create" && (
        <LessonDrawer
          mode={{ kind: drawer, lesson: l }}
          onClose={() => setDrawer(null)}
          onSaved={(saved) => {
            setDrawer(null);
            if (saved.id !== l.id) navigate(`/education/lessons/lesson/${saved.id}`);
          }}
        />
      )}
      <ConfirmDialog open={archiving} onOpenChange={setArchiving} title={t("lesson.archive_title")} destructive onConfirm={() => void archive()} />
    </div>
  );
}
