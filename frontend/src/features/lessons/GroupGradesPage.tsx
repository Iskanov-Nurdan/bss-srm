import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Plus } from "lucide-react";
import { toast } from "sonner";
import { educationApi } from "@/api/education";
import { isApiError } from "@/api/errors";
import { lessonsApi, type Grade } from "@/api/lessons";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input, Select } from "@/components/ui/form";
import { Badge, Card, EmptyState, ErrorState, PageHeader, PageLoader } from "@/components/ui/misc";
import { toastError } from "@/lib/form";
import { useCanAnywhere, useDocumentTitle, useUrlState } from "@/lib/hooks";
import { usePageAction } from "@/app/pageAction";
import { GradeDialog, GradeHistoryDialog, gradeText } from "./GradeDialogs";
import { t } from "@/i18n";

const DEFAULTS = { a: "" };

export default function GroupGradesPage() {
  const { id = "" } = useParams();
  const url = useUrlState(DEFAULTS);
  const canCreate = useCanAnywhere("education.grades.create");
  const canUpdate = useCanAnywhere("education.grades.update");
  const group = useQuery({ queryKey: ["group", id], queryFn: () => educationApi.group(id) });
  const roster = useQuery({ queryKey: ["group-students", id], queryFn: () => educationApi.groupStudents(id), enabled: !!group.data });
  const list = useQuery({ queryKey: ["assessments", id], queryFn: () => lessonsApi.assessments({ group: id, page_size: 100 }), enabled: !!group.data });
  const assessment = list.data?.results.find((a) => a.id === url.get("a")) ?? list.data?.results[0];
  const grades = useQuery({ queryKey: ["grades", assessment?.id], queryFn: () => lessonsApi.grades(assessment!.id), enabled: !!assessment });
  useDocumentTitle(group.data ? `${t("grades.title")} · ${group.data.name}` : t("grades.title"));
  const [creating, setCreating] = useState(false);
  const [editing, setEditing] = useState<{ student: { enrollment_id: string; full_name: string }; grade: Grade | null } | null>(null);
  const [history, setHistory] = useState<Grade | null>(null);
  usePageAction(canCreate && group.data ? { icon: Plus, label: t("grades.create_assessment"), onClick: () => setCreating(true) } : null);

  if (group.isLoading) return <PageLoader />;
  if (group.isError || !group.data)
    return (
      <Card>
        <ErrorState message={isApiError(group.error) && group.error.status === 404 ? t("edu.groups.not_found") : undefined} onRetry={() => group.refetch()} />
      </Card>
    );

  // действующие студенты и все, у кого уже есть оценка (в т.ч. выбывшие)
  const byEnrollment = new Map((grades.data?.grades ?? []).map((g) => [g.enrollment_id, g]));
  const rows = (roster.data ?? [])
    .filter((e) => e.status === "active" || byEnrollment.has(e.id))
    .map((e) => ({ enrollment_id: e.id, full_name: e.student.full_name, grade: byEnrollment.get(e.id) ?? null }));

  return (
    <div className="space-y-5">
      <Link to={`/education/groups/group/${id}`} className="inline-flex min-h-11 items-center gap-1 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4" aria-hidden />
        {group.data.name}
      </Link>
      <PageHeader
        title={t("grades.title")}
        description={group.data.name}
        actions={
          canCreate && (
            <Button className="max-md:hidden!" onClick={() => setCreating(true)}>
              <Plus className="size-4" aria-hidden />
              {t("grades.create_assessment")}
            </Button>
          )
        }
      />
      {list.isLoading ? (
        <PageLoader />
      ) : list.isError ? (
        <Card>
          <ErrorState onRetry={() => list.refetch()} />
        </Card>
      ) : !assessment ? (
        <Card>
          <EmptyState title={t("grades.no_assessments")} />
        </Card>
      ) : (
        <Card>
          <div className="space-y-2 px-5 pt-5">
            <Select aria-label={t("grades.assessment")} value={assessment.id} onChange={(e) => url.set({ a: e.target.value })}>
              {list.data!.results.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.title}
                </option>
              ))}
            </Select>
            <p className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
              <Badge className={assessment.status === "published" ? "bg-success/15 text-success" : "bg-muted text-muted-foreground"}>{t(`grades.status.${assessment.status}`)}</Badge>
              {t("grades.max", { max: Number(assessment.max_score) })}
            </p>
          </div>
          {roster.isLoading || grades.isLoading ? (
            <PageLoader />
          ) : roster.isError || grades.isError ? (
            <ErrorState
              onRetry={() => {
                void roster.refetch();
                void grades.refetch();
              }}
            />
          ) : rows.length === 0 ? (
            <EmptyState title={t("edu.group.roster_empty")} />
          ) : (
            <ul className="divide-y divide-border/60">
              {rows.map((r) => (
                <li key={r.enrollment_id} className="flex flex-wrap items-center gap-x-4 gap-y-2 px-5 py-4 text-sm">
                  <div className="min-w-0 flex-1 basis-40">
                    <p className="font-medium break-words">{r.full_name}</p>
                    {r.grade?.comment && <p className="text-xs break-words text-muted-foreground">{r.grade.comment}</p>}
                  </div>
                  <p className="text-base font-semibold tabular-nums">{r.grade ? gradeText(r.grade.score, r.grade.mark) : "—"}</p>
                  <div className="flex flex-wrap gap-2">
                    {(r.grade ? canUpdate : canCreate && canUpdate) && (
                      <Button variant="outline" size="sm" onClick={() => setEditing({ student: r, grade: r.grade })}>
                        {t(r.grade ? "grades.correct" : "grades.set")}
                      </Button>
                    )}
                    {r.grade && (
                      <Button variant="ghost" size="sm" onClick={() => setHistory(r.grade)}>
                        {t("grades.history")}
                      </Button>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      )}
      {creating && <AssessmentDialog groupId={id} onClose={() => setCreating(false)} onCreated={(a) => url.set({ a })} />}
      {editing && assessment && <GradeDialog assessment={assessment} student={editing.student} grade={editing.grade} onClose={() => setEditing(null)} />}
      {history && <GradeHistoryDialog grade={history} onClose={() => setHistory(null)} />}
    </div>
  );
}

function AssessmentDialog({ groupId, onClose, onCreated }: { groupId: string; onClose: () => void; onCreated: (id: string) => void }) {
  const qc = useQueryClient();
  const [title, setTitle] = useState("");
  const [max, setMax] = useState("100");
  const [touched, setTouched] = useState(false);
  const [busy, setBusy] = useState(false);
  const badMax = !(Number(max.replace(",", ".")) > 0);
  const submit = async () => {
    setTouched(true);
    if (!title.trim() || badMax) return;
    setBusy(true);
    try {
      const a = await lessonsApi.createAssessment({ group_id: groupId, title: title.trim(), max_score: max.replace(",", ".") });
      await qc.invalidateQueries({ queryKey: ["assessments", groupId] });
      toast.success(t("common.saved"));
      onCreated(a.id);
      onClose();
    } catch (e) {
      toastError(e);
      setBusy(false);
    }
  };
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()} title={t("grades.create_assessment")}>
      <form
        noValidate
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          void submit();
        }}
      >
        <Field label={t("grades.assessment_title")} required error={touched && !title.trim() ? t("validation.required") : undefined}>
          {(p) => <Input {...p} maxLength={255} value={title} onChange={(e) => setTitle(e.target.value)} />}
        </Field>
        <Field label={t("grades.max_score")} required error={touched && badMax ? t("grades.positive") : undefined}>
          {(p) => <Input {...p} inputMode="decimal" value={max} onChange={(e) => setMax(e.target.value)} />}
        </Field>
        <div className="flex flex-wrap justify-end gap-2">
          <Button variant="outline" onClick={onClose}>
            {t("common.cancel")}
          </Button>
          <Button type="submit" loading={busy}>
            {t("common.save")}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
