import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { FolderTree, Upload } from "lucide-react";
import { categoriesApi, documentsApi } from "@/api/endpoints";
import { CONFIDENTIALITIES } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Input, Select } from "@/components/ui/form";
import { Badge, Card, EmptyState, ErrorState, PageHeader, Skeleton, TableWrap, tdCls, thCls } from "@/components/ui/misc";
import { Pagination } from "@/components/ui/pagination";
import { formatDate, useOrgTz } from "@/lib/dates";
import { useCan, useDebouncedValue, useDocumentTitle, useUrlState, useVisibleDepartments } from "@/lib/hooks";
import { formatBytes } from "@/lib/utils";
import { ConfidentialityBadge } from "./common";
import { usePageAction } from "@/app/pageAction";
import { UploadDialog } from "./UploadDialog";
import { t } from "@/i18n";

const PAGE_SIZE = 25;
const DEFAULTS = { search: "", department: "", category: "", confidentiality: "", tag: "", archived: "false", ordering: "-updated_at", page: "1" };

export default function DocumentsPage() {
  useDocumentTitle(t("nav.documents"));
  const url = useUrlState(DEFAULTS);
  const tz = useOrgTz();
  const canUpload = useCan("documents.upload");
  const canCats = true;
  const departments = useVisibleDepartments();
  const cats = useQuery({ queryKey: ["categories"], queryFn: () => categoriesApi.list(), staleTime: 60_000 });
  const [uploading, setUploading] = useState(false);
  usePageAction(canUpload ? { icon: Upload, label: t("docs.upload"), onClick: () => setUploading(true) } : null);
  const [text, setText] = useState(url.get("search"));
  const debounced = useDebouncedValue(text, 300);
  const urlSearch = url.get("search");
  const setUrl = url.set;
  useEffect(() => {
    if (debounced !== urlSearch) setUrl({ search: debounced });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debounced]);
  const page = Number(url.get("page")) || 1;
  const params = { search: urlSearch, department: url.get("department"), category: url.get("category"), confidentiality: url.get("confidentiality"), tag: url.get("tag").toLowerCase(), archived: url.get("archived"), ordering: url.get("ordering"), page, page_size: PAGE_SIZE };
  const q = useQuery({ queryKey: ["documents", params], queryFn: () => documentsApi.list(params), placeholderData: (p) => p });

  return (
    <div>
      <PageHeader
        title={t("nav.documents")}
        actions={
          <>
            {canCats && (
              <Link to="/documents/categories">
                <Button variant="outline">
                  <FolderTree className="size-4" aria-hidden />
                  {t("docs.categories")}
                </Button>
              </Link>
            )}
            {canUpload && (
              <Button className="max-md:hidden!" onClick={() => setUploading(true)}>
                <Upload className="size-4" aria-hidden />
                {t("docs.upload")}
              </Button>
            )}
          </>
        }
      />
      <Card>
        <div className="flex flex-wrap items-center gap-2 border-b p-3">
          <Input type="search" aria-label={t("common.search")} placeholder={t("docs.search")} className="max-w-xs min-w-48 flex-1" value={text} onChange={(e) => setText(e.target.value)} />
          <Select aria-label={t("task.department")} className="w-auto" value={url.get("department")} onChange={(e) => url.set({ department: e.target.value })}>
            <option value="">{t("task.all_departments")}</option>
            {departments.data.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
              </option>
            ))}
          </Select>
          <Select aria-label={t("docs.category")} className="w-auto" value={url.get("category")} onChange={(e) => url.set({ category: e.target.value })}>
            <option value="">{t("docs.all_categories")}</option>
            {cats.data?.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </Select>
          <Select aria-label={t("docs.confidentiality")} className="w-auto" value={url.get("confidentiality")} onChange={(e) => url.set({ confidentiality: e.target.value })}>
            <option value="">{t("docs.any_conf")}</option>
            {CONFIDENTIALITIES.map((c) => (
              <option key={c} value={c}>
                {t(`conf.${c}`)}
              </option>
            ))}
          </Select>
          <Input aria-label={t("docs.tag_filter")} placeholder={t("docs.tag_filter")} className="w-36" value={url.get("tag")} onChange={(e) => url.set({ tag: e.target.value })} />
          <Select aria-label={t("docs.archive")} className="w-auto" value={url.get("archived")} onChange={(e) => url.set({ archived: e.target.value })}>
            <option value="false">{t("docs.not_archived")}</option>
            <option value="true">{t("docs.only_archived")}</option>
            <option value="all">{t("common.all")}</option>
          </Select>
        </div>
        {q.isLoading && (
          <div className="space-y-2 p-4">
            {Array.from({ length: 6 }).map((_, i) => (
              <Skeleton key={i} className="h-11" />
            ))}
          </div>
        )}
        {q.isError && <ErrorState onRetry={() => q.refetch()} />}
        {q.data && q.data.results.length === 0 && <EmptyState title={t("docs.empty")} description={t("common.empty_filtered")} />}
        {q.data && q.data.results.length > 0 && (
          <>
            <TableWrap>
              <table className="w-full text-sm">
                <thead>
                  <tr>
                    <th className={thCls}>{t("docs.title")}</th>
                    <th className={thCls}>{t("docs.category")}</th>
                    <th className={thCls}>{t("task.department")}</th>
                    <th className={thCls}>{t("docs.owner")}</th>
                    <th className={thCls}>{t("docs.version")}</th>
                    <th className={thCls}>{t("docs.updated")}</th>
                  </tr>
                </thead>
                <tbody>
                  {q.data.results.map((d) => (
                    <tr key={d.id} className="hover:bg-muted/40">
                      <td className={`${tdCls} max-w-[22rem]`}>
                        <Link to={`/documents/document/${d.id}`} className="font-medium hover:text-primary hover:underline">
                          {d.title}
                        </Link>
                        <span className="mt-1 flex flex-wrap items-center gap-1.5">
                          <ConfidentialityBadge value={d.confidentiality} />
                          {d.is_archived && <Badge className="text-muted-foreground">{t("docs.archived")}</Badge>}
                          {d.tags.map((tag) => (
                            <span key={tag} className="text-xs text-muted-foreground">
                              #{tag}
                            </span>
                          ))}
                        </span>
                      </td>
                      <td className={tdCls}>{d.category?.name ?? "—"}</td>
                      <td className={tdCls}>{d.department?.name ?? "—"}</td>
                      <td className={tdCls}>{d.owner.full_name}</td>
                      <td className={`${tdCls} whitespace-nowrap text-muted-foreground`}>
                        v{d.current_version.version} · {formatBytes(d.current_version.size)}
                      </td>
                      <td className={`${tdCls} whitespace-nowrap text-muted-foreground`}>{formatDate(d.updated_at, tz)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </TableWrap>
            <Pagination page={page} pageSize={PAGE_SIZE} count={q.data.count} onPage={(p) => url.set({ page: String(p) }, false)} />
          </>
        )}
      </Card>
      {canUpload && <UploadDialog open={uploading} onOpenChange={setUploading} />}
    </div>
  );
}
