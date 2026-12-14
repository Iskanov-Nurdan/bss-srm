import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, MessageSquare } from "lucide-react";
import { toast } from "sonner";
import { ATTENDANCE_STATUSES, lessonsApi, type AttendanceRecord, type AttendanceRow, type AttendanceStatus, type Lesson } from "@/api/lessons";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/form";
import { Card, EmptyState, ErrorState, PageLoader } from "@/components/ui/misc";
import { toastError } from "@/lib/form";
import { useCanAnywhere } from "@/lib/hooks";
import { usePageAction } from "@/app/pageAction";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";

const PICKED: Record<AttendanceStatus, string> = {
  present: "bg-success/20 text-success ring-success",
  late: "bg-warning/25 text-warning ring-warning",
  absent: "bg-destructive/15 text-destructive ring-destructive",
  excused: "bg-info/20 text-info ring-info",
};

type Draft = Partial<Pick<AttendanceRow, "status" | "note">>;

/** Отметка всей группы на карточке занятия. Отправляются только изменённые строки. */
export function AttendancePanel({ lesson }: { lesson: Lesson }) {
  const qc = useQueryClient();
  const canUpdate = useCanAnywhere("education.attendance.update");
  const started = new Date(lesson.starts_at).getTime() <= Date.now();
  const q = useQuery({ queryKey: ["attendance", lesson.id], queryFn: () => lessonsApi.attendance(lesson.id) });
  const [drafts, setDrafts] = useState<Record<string, Draft>>({});
  const [noteOpen, setNoteOpen] = useState<Record<string, boolean>>({});
  const [saving, setSaving] = useState(false);

  const editable = canUpdate && started;
  const rows = (q.data?.records ?? []).map((r) => ({ ...r, ...drafts[r.enrollment_id] }));
  const changes: AttendanceRecord[] = rows.flatMap((r, i) => {
    const saved = q.data!.records[i];
    return r.status && (r.status !== saved.status || r.note !== saved.note) ? [{ enrollment_id: r.enrollment_id, status: r.status, note: r.note.trim() }] : [];
  });
  const marked = rows.filter((r) => r.status).length;
  const set = (id: string, patch: Draft) => setDrafts((d) => ({ ...d, [id]: { ...d[id], ...patch } }));

  const save = async () => {
    if (saving || !changes.length) return;
    setSaving(true);
    try {
      const sheet = await lessonsApi.markAttendance(lesson.id, changes);
      qc.setQueryData(["attendance", lesson.id], sheet);
      setDrafts({});
      toast.success(t("attendance.saved"));
    } catch (e) {
      toastError(e);
    } finally {
      setSaving(false);
    }
  };
  usePageAction(editable && changes.length ? { icon: Check, label: t("attendance.save"), onClick: () => void save() } : null);

  return (
    <Card>
      <div className="flex flex-wrap items-center justify-between gap-2 px-5 pt-5">
        <div>
          <h2 className="text-lg font-semibold">{t("attendance.title")}</h2>
          {q.data && rows.length > 0 && (
            <p className="text-sm text-muted-foreground" role="status">
              {t("attendance.progress", { marked, total: rows.length })}
            </p>
          )}
        </div>
        {editable && rows.length > marked && (
          <Button variant="outline" onClick={() => rows.filter((r) => !r.status).forEach((r) => set(r.enrollment_id, { status: "present" }))}>
            {t("attendance.all_present")}
          </Button>
        )}
      </div>
      {!started && <p className="px-5 pt-2 text-sm text-muted-foreground">{t("attendance.not_started")}</p>}
      {q.isLoading ? (
        <PageLoader />
      ) : q.isError ? (
        <ErrorState onRetry={() => q.refetch()} />
      ) : rows.length === 0 ? (
        <EmptyState title={t("attendance.empty")} />
      ) : (
        <ul className="divide-y divide-border/60">
          {rows.map((r) => (
            <li key={r.enrollment_id} className="space-y-2 px-5 py-4">
              <div className="flex flex-wrap items-center gap-x-4 gap-y-2 lg:flex-nowrap">
                <p className="min-w-0 basis-full text-sm font-medium break-words lg:flex-1 lg:basis-0">{r.student.full_name}</p>
                <div role="radiogroup" aria-label={r.student.full_name} className="grid w-full grid-cols-2 gap-2 sm:grid-cols-4 lg:w-auto">
                  {ATTENDANCE_STATUSES.map((s) => (
                    <button
                      key={s}
                      type="button"
                      role="radio"
                      aria-checked={r.status === s}
                      disabled={!editable}
                      onClick={() => set(r.enrollment_id, { status: s })}
                      className={cn(
                        "min-h-11 rounded-control px-3 text-sm transition disabled:cursor-default disabled:opacity-60",
                        r.status === s ? cn("font-medium ring-1 ring-inset", PICKED[s]) : "bg-muted/70 text-muted-foreground enabled:hover:bg-muted",
                      )}
                    >
                      {t(`attendance.status.${s}`)}
                    </button>
                  ))}
                </div>
                {editable && (
                  <Button
                    variant="ghost"
                    size="sm"
                    aria-expanded={!!noteOpen[r.enrollment_id] || !!r.note}
                    disabled={!r.status}
                    onClick={() => setNoteOpen((n) => ({ ...n, [r.enrollment_id]: !n[r.enrollment_id] }))}
                  >
                    <MessageSquare className="size-4" aria-hidden />
                    {t("attendance.note")}
                  </Button>
                )}
              </div>
              {editable && (noteOpen[r.enrollment_id] || r.note) ? (
                <Input aria-label={`${t("attendance.note")}: ${r.student.full_name}`} maxLength={255} value={r.note} onChange={(e) => set(r.enrollment_id, { note: e.target.value })} />
              ) : (
                r.note && <p className="text-xs break-words text-muted-foreground">{r.note}</p>
              )}
            </li>
          ))}
        </ul>
      )}
      {editable && rows.length > 0 && (
        <div className="flex justify-end px-5 pb-5 max-md:hidden">
          <Button loading={saving} disabled={!changes.length} onClick={() => void save()}>
            {t("attendance.save")}
          </Button>
        </div>
      )}
    </Card>
  );
}
