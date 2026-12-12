import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import { toast } from "sonner";
import { educationApi, type EduEnrollment, type GroupStatus } from "@/api/education";
import { isApiError } from "@/api/errors";
import { ConfirmDialog } from "@/components/dialogs";
import { Button } from "@/components/ui/button";
import { Card, EmptyState, ErrorState, PageHeader, PageLoader } from "@/components/ui/misc";
import { formatPlainDate } from "@/lib/dates";
import { toastError } from "@/lib/form";
import { useDocumentTitle } from "@/lib/hooks";
import { CloseEnrollmentDialog } from "./CloseEnrollmentDialog";
import { EnrollDrawer } from "./EnrollDrawer";
import { EduBadge, GROUP_TRANSITIONS, money, useEduCan } from "./common";
import { GroupFormDrawer } from "./GroupFormDrawer";
import { GroupLessonLinks } from "@/features/lessons/GroupLessonLinks";
import { t } from "@/i18n";

export default function GroupDetailPage() {
  const { id = "" } = useParams();
  const can = useEduCan();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["group", id], queryFn: () => educationApi.group(id) });
  const roster = useQuery({ queryKey: ["group-students", id], queryFn: () => educationApi.groupStudents(id), enabled: !!q.data });
  useDocumentTitle(q.data?.name ?? t("nav.groups"));
  const [editing, setEditing] = useState(false);
  const [pending, setPending] = useState<GroupStatus | null>(null);
  const [enrolling, setEnrolling] = useState(false);
  const [closing, setClosing] = useState<EduEnrollment | null>(null);

  if (q.isLoading) return <PageLoader />;
  if (q.isError || !q.data)
    return (
      <Card>
        <ErrorState message={isApiError(q.error) && q.error.status === 404 ? t("edu.groups.not_found") : undefined} onRetry={() => q.refetch()} />
      </Card>
    );
  const g = q.data;
  const canEnroll = can.enroll && (g.status === "planned" || g.status === "active") && g.free > 0;
  const next = can.manageGroups ? GROUP_TRANSITIONS[g.status] : [];
  const pct = g.capacity ? Math.min(100, Math.round((g.taken / g.capacity) * 100)) : 0;

  const run = async (status: GroupStatus) => {
    try {
      await educationApi.transitionGroup(g.id, status);
      toast.success(t("edu.group.status_changed"));
      void qc.invalidateQueries({ queryKey: ["group", id] });
      void qc.invalidateQueries({ queryKey: ["groups"] });
      void qc.invalidateQueries({ queryKey: ["group-students", id] });
      setPending(null);
    } catch (e) {
      toastError(e);
      setPending(null);
    }
  };

  return (
    <div className="space-y-5">
      <Link to="/education/groups" className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4" aria-hidden />
        {t("edu.back_groups")}
      </Link>
      <PageHeader
        title={g.name}
        description={
          <span className="flex flex-wrap items-center gap-2">
            <EduBadge kind="group" status={g.status} />
            <span>
              {g.course.name} · {g.branch.name}
            </span>
          </span>
        }
        actions={
          can.manageGroups && (
            <>
              {(g.status === "planned" || g.status === "active") && (
                <Button variant="outline" onClick={() => setEditing(true)}>
                  {t("common.edit")}
                </Button>
              )}
              {next.map((s) => (
                <Button key={s} variant={s === "cancelled" ? "destructive" : "default"} onClick={() => setPending(s)}>
                  {t(`edu.group.to.${s}` as never)}
                </Button>
              ))}
            </>
          )
        }
      />
      <Card className="space-y-4 p-5">
        <div>
          <p className="text-xs text-muted-foreground">{t("edu.group.places")}</p>
          <p className="text-sm font-medium">{t("edu.group.places_value", { taken: g.taken, capacity: g.capacity, free: g.free })}</p>
          <div className="mt-2 h-2 overflow-hidden rounded-full bg-muted" role="progressbar" aria-valuemin={0} aria-valuemax={g.capacity} aria-valuenow={g.taken} aria-label={t("edu.group.places")}>
            <div className="h-full rounded-full bg-primary" style={{ width: `${pct}%` }} />
          </div>
        </div>
        <dl className="grid gap-3 text-sm sm:grid-cols-2">
          <div>
            <dt className="text-xs text-muted-foreground">{t("edu.group.start")}</dt>
            <dd>{formatPlainDate(g.start_date)}</dd>
          </div>
          <div>
            <dt className="text-xs text-muted-foreground">{t("edu.group.end")}</dt>
            <dd>{formatPlainDate(g.end_date)}</dd>
          </div>
        </dl>
      </Card>
      <GroupLessonLinks groupId={g.id} />
      <Card>
        <div className="flex flex-wrap items-center justify-between gap-2 px-5 pt-5">
          <h2 className="text-lg font-semibold">{t("edu.group.roster")}</h2>
          {canEnroll && <Button onClick={() => setEnrolling(true)}>{t("edu.enroll")}</Button>}
        </div>
        {roster.isLoading ? (
          <PageLoader />
        ) : roster.isError ? (
          <ErrorState onRetry={() => roster.refetch()} />
        ) : roster.data && roster.data.length > 0 ? (
          <ul className="divide-y divide-border/60">
            {roster.data.map((e) => (
              <li key={e.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 px-5 py-4 text-sm">
                <div className="min-w-0 flex-1">
                  <Link to={`/education/students/student/${e.student.id}`} className="font-medium break-words hover:text-primary hover:underline">
                    {e.student.full_name}
                  </Link>
                  <p className="text-xs text-muted-foreground">
                    {formatPlainDate(e.start_date)}
                    {can.setPrice && ` · ${money(e.price)}`}
                  </p>
                </div>
                <EduBadge kind="enrollment" status={e.status} />
                {can.closeEnrollment && e.status === "active" && (
                  <Button variant="outline" size="sm" onClick={() => setClosing(e)}>
                    {t("edu.enrollment.close")}
                  </Button>
                )}
              </li>
            ))}
          </ul>
        ) : (
          <EmptyState title={t("edu.group.roster_empty")} />
        )}
      </Card>
      {can.manageGroups && <GroupFormDrawer group={g} open={editing} onOpenChange={setEditing} />}
      <ConfirmDialog
        open={!!pending}
        onOpenChange={(o) => !o && setPending(null)}
        title={pending ? t(`edu.group.to.${pending}` as never) : ""}
        description={pending === "finished" ? t("edu.group.finish_hint") : undefined}
        destructive={pending === "cancelled"}
        onConfirm={() => pending && void run(pending)}
      />
      {canEnroll && (
        <EnrollDrawer group={g} enrolledIds={(roster.data ?? []).filter((e) => e.status === "active").map((e) => e.student.id)} open={enrolling} onOpenChange={setEnrolling} />
      )}
      <CloseEnrollmentDialog enrollment={closing} onClose={() => setClosing(null)} />
    </div>
  );
}
