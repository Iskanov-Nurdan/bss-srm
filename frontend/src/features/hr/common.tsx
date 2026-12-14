import { useQuery } from "@tanstack/react-query";
import { usersApi } from "@/api/endpoints";
import type { ChecklistRun } from "@/api/hr";
import type { UUID } from "@/api/types";
import { Badge } from "@/components/ui/misc";
import { t } from "@/i18n";
import { cn } from "@/lib/utils";

const TONE = {
  active: "bg-sky-100 text-sky-800 dark:bg-sky-950 dark:text-sky-200",
  done: "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-200",
  cancelled: "bg-muted text-muted-foreground",
  warn: "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-200",
};

export function RunBadges({ run }: { run: ChecklistRun }) {
  return (
    <span className="flex flex-wrap items-center gap-1.5">
      <Badge className={TONE[run.status]}>{t(`hr.run_status.${run.status}`)}</Badge>
      {run.status === "active" && run.approval_status === "pending" && (
        <Badge className={TONE.warn}>{t("hr.approval.pending")}</Badge>
      )}
      {run.access_revoked_at && <Badge className={cn(TONE.warn)}>{t("hr.access_revoked")}</Badge>}
    </span>
  );
}

/** Имена по id через /users/lookup/. Отключённые учётки lookup не отдаёт — для них «—». */
export function useUserNames(ids: (UUID | null)[]) {
  const wanted = [...new Set(ids.filter((x): x is UUID => !!x))].sort();
  const q = useQuery({
    queryKey: ["users", "lookup", "names", wanted.join(",")],
    queryFn: () => usersApi.lookup({ ids: wanted.slice(0, 50) }),
    enabled: wanted.length > 0,
    staleTime: 60_000,
  });
  return (id: UUID | null) => q.data?.find((u) => u.id === id)?.full_name ?? "—";
}

export const runPath = (run: Pick<ChecklistRun, "kind" | "id">) => `/hr/${run.kind}/${run.id}`;
