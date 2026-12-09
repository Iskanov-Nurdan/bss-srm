import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Archive, ArchiveRestore, ArrowLeft, Download, Eye, FileText, Pencil, Trash2, Upload } from "lucide-react";
import { toast } from "sonner";
import { documentsApi, filesApi } from "@/api/endpoints";
import { saveBlob } from "@/api/binary";
import { isApiError } from "@/api/errors";
import type { DocumentVersion } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Badge, Card, ErrorState, PageLoader } from "@/components/ui/misc";
import { Tabs } from "@/components/ui/tabs";
import { ConfirmDialog } from "@/components/dialogs";
import { PreviewDialog } from "@/components/PreviewDialog";
import { StatusBadge } from "@/components/badges";
import { UserChip } from "@/components/UserAvatar";
import { formatDateTime, useOrgTz } from "@/lib/dates";
import { toastError } from "@/lib/form";
import { usePageAction } from "@/app/pageAction";
import { useDocumentTitle, useOrganization, useUrlState } from "@/lib/hooks";
import { formatBytes } from "@/lib/utils";
import { ConfidentialityBadge } from "./common";
import { AccessTab, DocumentHistoryTab, EditDocumentDialog, VersionDialog } from "./DocumentDialogs";
import { t } from "@/i18n";

type Tab = "versions" | "access" | "history";

export default function DocumentDetailPage() {
  const { id = "" } = useParams();
  const tz = useOrgTz();
  const qc = useQueryClient();
  const navigate = useNavigate();
  const org = useOrganization();
  const url = useUrlState({ tab: "versions" });
  const tab = url.get("tab") as Tab;
  const [preview, setPreview] = useState<DocumentVersion | "current" | null>(null);
  const [versionOpen, setVersionOpen] = useState(false);
  const [editOpen, setEditOpen] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);

  const q = useQuery({ queryKey: ["document", id], queryFn: () => documentsApi.get(id) });
  const doc = q.data;
  usePageAction(null);
  useDocumentTitle(doc?.title ?? t("nav.documents"));

  const archive = useMutation({
    mutationFn: (archived: boolean) => documentsApi.archive(id, archived),
    onSuccess: (d) => {
      qc.setQueryData(["document", id], d);
      void qc.invalidateQueries({ queryKey: ["documents"] });
      toast.success(d.is_archived ? t("docs.archived_ok") : t("docs.unarchived_ok"));
    },
    onError: toastError,
  });
  const del = useMutation({
    mutationFn: () => documentsApi.remove(id),
    onSuccess: () => {
      toast.success(t("docs.deleted"));
      void qc.invalidateQueries({ queryKey: ["documents"] });
      navigate("/documents", { replace: true });
    },
    onError: toastError,
  });

  if (q.isLoading) return <PageLoader />;
  if (q.isError || !doc)
    return (
      <Card>
        <ErrorState message={isApiError(q.error) && q.error.status === 404 ? t("docs.not_found") : undefined} onRetry={() => q.refetch()} />
      </Card>
    );

  const download = async (version?: string, fallback?: string) => {
    try {
      const r = await filesApi.documentFile(id, { version });
      saveBlob(r.blob, r.filename ?? fallback ?? doc.current_version.original_filename);
    } catch (e) {
      toastError(e);
    }
  };
  const previewLimit = (org.data?.preview_max_size_mb ?? 20) * 1024 * 1024;
  const canPreviewCurrent = doc.can_preview && doc.current_version.size <= previewLimit;
  const previewVersion = typeof preview === "object" && preview ? preview : null;

  const tabs: { value: Tab; label: string }[] = [
    { value: "versions", label: `${t("docs.versions")} (${doc.versions.length})` },
    ...(doc.permissions.can_manage ? [{ value: "access" as Tab, label: t("docs.access") }] : []),
    ...(doc.permissions.can_view_history ? [{ value: "history" as Tab, label: t("task.history") }] : []),
  ];

  return (
    <div className="space-y-5">
      <Link to="/documents" className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4" aria-hidden />
        {t("nav.documents")}
      </Link>
      <header className="space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          <ConfidentialityBadge value={doc.confidentiality} />
          {doc.is_archived && <Badge className="text-muted-foreground">{t("docs.archived")}</Badge>}
          {doc.category && <Badge className="text-muted-foreground">{doc.category.name}</Badge>}
          {doc.tags.map((tag) => (
            <span key={tag} className="text-xs text-muted-foreground">
              #{tag}
            </span>
          ))}
        </div>
        <h1 className="text-2xl font-semibold tracking-tight break-words">{doc.title}</h1>
        <div className="flex flex-wrap gap-2">
          {canPreviewCurrent && (
            <Button size="sm" onClick={() => setPreview("current")}>
              <Eye className="size-4" aria-hidden />
              {t("docs.preview")}
            </Button>
          )}
          {doc.permissions.can_download && (
            <Button size="sm" variant={canPreviewCurrent ? "outline" : "default"} onClick={() => void download()}>
              <Download className="size-4" aria-hidden />
              {t("common.download")}
            </Button>
          )}
          {doc.permissions.can_edit && !doc.is_archived && (
            <>
              <Button size="sm" variant="outline" onClick={() => setVersionOpen(true)}>
                <Upload className="size-4" aria-hidden />
                {t("docs.new_version")}
              </Button>
              <Button size="sm" variant="outline" onClick={() => setEditOpen(true)}>
                <Pencil className="size-4" aria-hidden />
                {t("common.edit")}
              </Button>
            </>
          )}
          {doc.permissions.can_manage && (
            <>
              <Button size="sm" variant="outline" loading={archive.isPending} onClick={() => archive.mutate(!doc.is_archived)}>
                {doc.is_archived ? <ArchiveRestore className="size-4" aria-hidden /> : <Archive className="size-4" aria-hidden />}
                {doc.is_archived ? t("docs.unarchive") : t("docs.archive_action")}
              </Button>
              <Button size="sm" variant="ghost" className="text-destructive" onClick={() => setDeleteOpen(true)}>
                <Trash2 className="size-4" aria-hidden />
                {t("common.delete")}
              </Button>
            </>
          )}
        </div>
      </header>

      <div className="grid grid-cols-[minmax(0,1fr)] gap-5 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <Card className="p-5">
          <Tabs label={t("docs.sections")} items={tabs} value={tab} onChange={(v) => url.set({ tab: v })} className="mb-4" />
          {tab === "versions" && (
            <ul className="divide-y divide-border/50 rounded-control border">
              {doc.versions.map((v) => {
                const vPreview = v.can_preview && v.size <= previewLimit;
                return (
                  <li key={v.id} className="flex flex-wrap items-center gap-3 px-3 py-2.5">
                    <FileText className="size-5 shrink-0 text-muted-foreground" aria-hidden />
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-medium">
                        v{v.version} · {v.original_filename} {v.is_current && <Badge className="ml-1 border-primary/30 text-primary">{t("docs.current")}</Badge>}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {formatBytes(v.size)} · {v.uploaded_by.full_name} · {formatDateTime(v.created_at, tz)}
                      </p>
                      {v.comment && <p className="text-xs text-muted-foreground italic">«{v.comment}»</p>}
                    </div>
                    {vPreview && (
                      <Button variant="ghost" size="icon" aria-label={t("docs.preview_version", { n: v.version })} onClick={() => setPreview(v)}>
                        <Eye className="size-4" aria-hidden />
                      </Button>
                    )}
                    {doc.permissions.can_download && (
                      <Button variant="ghost" size="icon" aria-label={t("docs.download_version", { n: v.version })} onClick={() => void download(v.id, v.original_filename)}>
                        <Download className="size-4" aria-hidden />
                      </Button>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
          {tab === "access" && doc.permissions.can_manage && <AccessTab doc={doc} />}
          {tab === "history" && doc.permissions.can_view_history && <DocumentHistoryTab doc={doc} />}
        </Card>
        <aside className="space-y-5">
          <Card className="space-y-3 p-5 text-sm">
            <div>
              <p className="text-xs text-muted-foreground">{t("docs.owner")}</p>
              <UserChip user={doc.owner} />
            </div>
            <div>
              <p className="text-xs text-muted-foreground">{t("task.department")}</p>
              {doc.department?.name ?? "—"}
            </div>
            <div>
              <p className="text-xs text-muted-foreground">{t("docs.my_access")}</p>
              {t(`level.${doc.my_access}`)}
            </div>
            <div>
              <p className="text-xs text-muted-foreground">{t("docs.updated")}</p>
              {formatDateTime(doc.updated_at, tz)}
            </div>
            {doc.description && (
              <div>
                <p className="text-xs text-muted-foreground">{t("docs.description")}</p>
                <p className="break-words whitespace-pre-wrap">{doc.description}</p>
              </div>
            )}
            {!canPreviewCurrent && <p className="text-xs text-muted-foreground">{t("docs.no_preview")}</p>}
          </Card>
          <Card className="p-5">
            <h2 className="mb-2 text-sm font-semibold">{t("docs.linked_tasks")}</h2>
            {doc.linked_tasks.length === 0 ? (
              <p className="text-sm text-muted-foreground">—</p>
            ) : (
              <ul className="space-y-2 text-sm">
                {doc.linked_tasks.map((x) => (
                  <li key={x.id} className="flex items-center gap-2">
                    <Link to={`/tasks/task/${x.id}`} className="min-w-0 flex-1 truncate text-primary hover:underline">
                      T-{x.number} {x.title}
                    </Link>
                    <StatusBadge status={x.status} />
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </aside>
      </div>

      {preview && (
        <PreviewDialog
          open
          onOpenChange={(o) => !o && setPreview(null)}
          title={previewVersion ? `${doc.title} (v${previewVersion.version})` : doc.title}
          queryKey={["doc", id, previewVersion?.id ?? "current"]}
          load={() => filesApi.documentFile(id, { version: previewVersion?.id, inline: true })}
        />
      )}
      {doc.permissions.can_edit && <VersionDialog doc={doc} open={versionOpen} onOpenChange={setVersionOpen} />}
      {doc.permissions.can_edit && <EditDocumentDialog key={doc.updated_at} doc={doc} open={editOpen} onOpenChange={setEditOpen} />}
      <ConfirmDialog open={deleteOpen} onOpenChange={setDeleteOpen} title={t("docs.delete_title")} description={t("docs.delete_text")} destructive confirmLabel={t("common.delete")} loading={del.isPending} onConfirm={() => del.mutate()} />
    </div>
  );
}
