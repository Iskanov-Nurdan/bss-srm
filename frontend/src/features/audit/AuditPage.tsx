import { Fragment, useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ChevronDown, ChevronRight } from "lucide-react";
import { auditApi } from "@/api/endpoints";
import { AUDIT_ACTIONS, AUDIT_OBJECT_TYPES } from "@/api/types";
import { Input, Select } from "@/components/ui/form";
import { Badge, Card, EmptyState, ErrorState, PageHeader, Skeleton, TableWrap, tdCls, thCls } from "@/components/ui/misc";
import { Pagination } from "@/components/ui/pagination";
import { UserIdPicker } from "@/components/UserPicker";
import { formatDateTime, useOrgTz } from "@/lib/dates";
import { useDebouncedValue, useDocumentTitle, useUrlState } from "@/lib/hooks";
import { t } from "@/i18n";

const PAGE_SIZE = 50;
const DEFAULTS = { actor: "", action: "", object_type: "", created_after: "", created_before: "", ip: "", search: "", page: "1" };

function Changes({ value }: { value: Record<string, unknown> }) {
  const entries = Object.entries(value);
  if (entries.length === 0) return <span className="text-muted-foreground">—</span>;
  return (
    <dl className="grid gap-x-4 gap-y-1 text-xs sm:grid-cols-[max-content_1fr]">
      {entries.map(([k, v]) => (
        <div key={k} className="contents">
          <dt className="font-mono text-muted-foreground">{k}</dt>
          <dd className="font-mono break-all">{typeof v === "string" ? v : JSON.stringify(v)}</dd>
        </div>
      ))}
    </dl>
  );
}

export default function AuditPage() {
  useDocumentTitle(t("nav.audit"));
  const tz = useOrgTz();
  const url = useUrlState(DEFAULTS);
  const [open, setOpen] = useState<string | null>(null);
  const [text, setText] = useState(url.get("search"));
  const debounced = useDebouncedValue(text, 300);
  const urlSearch = url.get("search");
  const setUrl = url.set;
  useEffect(() => {
    if (debounced !== urlSearch) setUrl({ search: debounced });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debounced]);
  const page = Number(url.get("page")) || 1;
  const params = {
    actor: url.get("actor"),
    action: url.get("action"),
    object_type: url.get("object_type"),
    created_after: url.get("created_after"),
    created_before: url.get("created_before"),
    ip: url.get("ip"),
    search: urlSearch,
    page,
    page_size: PAGE_SIZE,
  };
  const q = useQuery({ queryKey: ["audit", params], queryFn: () => auditApi.list(params), placeholderData: (p) => p });

  return (
    <div>
      <PageHeader title={t("nav.audit")} description={t("audit.hint")} />
      <Card>
        <div className="grid gap-3 border-b p-3 sm:grid-cols-2 lg:grid-cols-4">
          <Input type="search" aria-label={t("common.search")} placeholder={t("audit.search")} value={text} onChange={(e) => setText(e.target.value)} />
          <UserIdPicker value={url.get("actor") ? [url.get("actor")] : []} onChange={(ids) => url.set({ actor: ids[0] ?? "" })} placeholder={t("audit.actor")} />
          <Select aria-label={t("audit.action")} value={url.get("action")} onChange={(e) => url.set({ action: e.target.value })}>
            <option value="">{t("audit.any_action")}</option>
            {AUDIT_ACTIONS.map((a) => (
              <option key={a} value={a}>
                {t(`audit.action.${a}`)}
              </option>
            ))}
          </Select>
          <Select aria-label={t("audit.object_type")} value={url.get("object_type")} onChange={(e) => url.set({ object_type: e.target.value })}>
            <option value="">{t("audit.any_object")}</option>
            {AUDIT_OBJECT_TYPES.map((a) => (
              <option key={a} value={a}>
                {t(`audit.object.${a}`)}
              </option>
            ))}
          </Select>
          <label className="text-xs text-muted-foreground">
            {t("period.from")}
            <Input type="date" className="mt-1 text-foreground" value={url.get("created_after")} onChange={(e) => url.set({ created_after: e.target.value })} />
          </label>
          <label className="text-xs text-muted-foreground">
            {t("period.to")}
            <Input type="date" className="mt-1 text-foreground" value={url.get("created_before")} onChange={(e) => url.set({ created_before: e.target.value })} />
          </label>
          <label className="text-xs text-muted-foreground">
            IP
            <Input className="mt-1 text-foreground" placeholder="10.0.0.5" value={url.get("ip")} onChange={(e) => url.set({ ip: e.target.value })} />
          </label>
        </div>
        {q.isLoading && <Skeleton className="m-4 h-48" />}
        {q.isError && <ErrorState onRetry={() => q.refetch()} />}
        {q.data && q.data.results.length === 0 && <EmptyState title={t("audit.empty")} description={t("common.empty_filtered")} />}
        {q.data && q.data.results.length > 0 && (
          <>
            <TableWrap>
              <table className="w-full text-sm">
                <thead className="border-b bg-muted/40">
                  <tr>
                    <th className={thCls} />
                    <th className={thCls}>{t("audit.time")}</th>
                    <th className={thCls}>{t("audit.actor")}</th>
                    <th className={thCls}>{t("audit.action")}</th>
                    <th className={thCls}>{t("audit.object")}</th>
                    <th className={thCls}>IP</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {q.data.results.map((a) => {
                    const expanded = open === a.id;
                    return (
                      <Fragment key={a.id}>
                        <tr className="hover:bg-muted/40">
                          <td className={tdCls}>
                            <button aria-expanded={expanded} aria-label={t("audit.toggle")} className="rounded p-1 hover:bg-muted" onClick={() => setOpen(expanded ? null : a.id)}>
                              {expanded ? <ChevronDown className="size-4" aria-hidden /> : <ChevronRight className="size-4" aria-hidden />}
                            </button>
                          </td>
                          <td className={`${tdCls} whitespace-nowrap`}>{formatDateTime(a.created_at, tz, "dd.MM.yyyy HH:mm:ss")}</td>
                          <td className={tdCls}>{a.actor?.full_name ?? a.actor_email}</td>
                          <td className={tdCls}>{t(`audit.action.${a.action}`)}</td>
                          <td className={tdCls}>
                            <span className="text-xs text-muted-foreground">{t(`audit.object.${a.object_type}`)}</span>
                            <span className="block">
                              {a.object_repr}
                              {a.is_masked && <Badge className="ml-2 text-muted-foreground">{t("audit.masked")}</Badge>}
                            </span>
                          </td>
                          <td className={`${tdCls} font-mono text-xs`}>{a.ip ?? "—"}</td>
                        </tr>
                        {expanded && (
                          <tr className="bg-muted/30">
                            <td />
                            <td colSpan={5} className="px-3 py-3">
                              {a.is_masked ? <p className="text-sm text-muted-foreground">{t("audit.masked_hint")}</p> : <Changes value={a.changes} />}
                              {a.target_user && <p className="mt-2 text-xs text-muted-foreground">{t("audit.target_user", { name: a.target_user.full_name })}</p>}
                              <p className="mt-2 text-xs break-all text-muted-foreground">{a.user_agent}</p>
                            </td>
                          </tr>
                        )}
                      </Fragment>
                    );
                  })}
                </tbody>
              </table>
            </TableWrap>
            <Pagination page={page} pageSize={PAGE_SIZE} count={q.data.count} onPage={(p) => url.set({ page: String(p) }, false)} />
          </>
        )}
      </Card>
    </div>
  );
}
