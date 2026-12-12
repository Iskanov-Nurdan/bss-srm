import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { approvalsApi, type ApprovalItem, type ApprovalTab } from "@/api/approvals";
import {
  Card,
  EmptyState,
  ErrorState,
  PageHeader,
  Skeleton,
  TableWrap,
  tdCls,
  thCls,
} from "@/components/ui/misc";
import { Pagination } from "@/components/ui/pagination";
import { Tabs } from "@/components/ui/tabs";
import { UserChip } from "@/components/UserAvatar";
import { formatDateTime, useOrgTz } from "@/lib/dates";
import { useDocumentTitle, useUrlState } from "@/lib/hooks";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";
import { ApprovalInstanceBadge, codeLabel, DecisionBadge } from "./shared";

const PAGE_SIZE = 25;
const TABS: ApprovalTab[] = ["pending", "decided"];
const DEFAULTS = { tab: "pending", page: "1" };

export default function ApprovalsPage() {
  useDocumentTitle(t("ap.title"));
  const url = useUrlState(DEFAULTS);
  const tab: ApprovalTab = TABS.includes(url.get("tab") as ApprovalTab)
    ? (url.get("tab") as ApprovalTab)
    : "pending";
  const page = Math.max(1, Number(url.get("page")) || 1);
  const q = useQuery({
    queryKey: ["approvals", tab, page],
    queryFn: () => approvalsApi.list({ tab, page, page_size: PAGE_SIZE }),
  });

  return (
    <div className="space-y-4">
      <PageHeader title={t("ap.title")} description={t("ap.description")} />
      <Tabs
        label={t("ap.title")}
        items={[
          { value: "pending", label: t("ap.tab_pending") },
          { value: "decided", label: t("ap.tab_decided") },
        ]}
        value={tab}
        onChange={(v) => url.set({ tab: v, page: "1" })}
      />
      {q.isLoading && <Skeleton className="h-40" />}
      {q.isError && (
        <Card>
          <ErrorState onRetry={() => q.refetch()} />
        </Card>
      )}
      {q.data && (
        <>
          {q.data.results.length === 0 ? (
            <Card>
              <EmptyState title={tab === "pending" ? t("ap.empty_pending") : t("ap.empty_decided")} />
            </Card>
          ) : (
            <ApprovalList items={q.data.results} tab={tab} />
          )}
          {q.data.count > PAGE_SIZE && (
            <Card>
              <Pagination
                page={page}
                pageSize={PAGE_SIZE}
                count={q.data.count}
                onPage={(p) => url.set({ page: String(p) }, false)}
              />
            </Card>
          )}
        </>
      )}
    </div>
  );
}

function DueLabel({ item }: { item: ApprovalItem }) {
  const tz = useOrgTz();
  if (!item.due_at) return <span className="text-muted-foreground">{t("ap.no_due")}</span>;
  return (
    <span className={cn("whitespace-nowrap tabular-nums", item.is_overdue && "font-medium text-destructive")}>
      {formatDateTime(item.due_at, tz)}
      {item.is_overdue && <span className="block text-xs">{t("ap.overdue")}</span>}
    </span>
  );
}

function ApprovalList({ items, tab }: { items: ApprovalItem[]; tab: ApprovalTab }) {
  const tz = useOrgTz();
  return (
    <>
      <Card className="max-xl:hidden">
        <TableWrap>
          <table className="w-full text-sm">
            <thead>
              <tr>
                <th className={thCls}>{t("ap.col_item")}</th>
                <th className={thCls}>{t("ap.col_initiator")}</th>
                <th className={thCls}>{t("ap.col_due")}</th>
                <th className={thCls}>{t("ap.col_status")}</th>
                {tab === "decided" && <th className={thCls}>{t("ap.col_my_decision")}</th>}
              </tr>
            </thead>
            <tbody className="divide-y">
              {items.map((it) => (
                <tr key={it.id} className="hover:bg-muted/40">
                  <td className={tdCls}>
                    <Link to={`/approvals/${it.id}`} className="font-medium text-primary hover:underline">
                      {it.title}
                    </Link>
                    <div className="text-xs text-muted-foreground">{codeLabel("process", it.code)}</div>
                  </td>
                  <td className={tdCls}>
                    <UserChip user={it.initiator} />
                  </td>
                  <td className={tdCls}>
                    <DueLabel item={it} />
                  </td>
                  <td className={tdCls}>
                    <ApprovalInstanceBadge status={it.instance_status} />
                  </td>
                  {tab === "decided" && (
                    <td className={tdCls}>
                      <div className="flex flex-col items-start gap-1">
                        <DecisionBadge decision={it.my_decision} />
                        {it.my_decided_at && (
                          <span className="text-xs text-muted-foreground tabular-nums">
                            {formatDateTime(it.my_decided_at, tz)}
                          </span>
                        )}
                      </div>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </TableWrap>
      </Card>
      <ul className="space-y-3 xl:hidden">
        {items.map((it) => (
          <li key={it.id} className="min-w-0">
            <Card className="min-w-0 space-y-2 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <ApprovalInstanceBadge status={it.instance_status} />
                {tab === "decided" && <DecisionBadge decision={it.my_decision} />}
              </div>
              <Link
                to={`/approvals/${it.id}`}
                className="flex min-h-11 items-center font-medium text-primary hover:underline"
              >
                {it.title}
              </Link>
              <div className="text-xs text-muted-foreground">{codeLabel("process", it.code)}</div>
              <UserChip user={it.initiator} />
              <div className="text-sm">
                <DueLabel item={it} />
              </div>
            </Card>
          </li>
        ))}
      </ul>
    </>
  );
}
