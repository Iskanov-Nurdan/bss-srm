import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { Download, Eye, FileText, Link2, Trash2, Unlink } from "lucide-react";
import { toast } from "sonner";
import { documentsApi, filesApi, tasksApi } from "@/api/endpoints";
import { useIdempotencyKey } from "@/api/idempotency";
import { saveBlob } from "@/api/binary";
import type { TaskDetail } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Input, Textarea } from "@/components/ui/form";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/misc";
import { ConfirmDialog } from "@/components/dialogs";
import { FileDropzone } from "@/components/FileDropzone";
import { HistoryEntry } from "@/components/HistoryEntry";
import { PreviewDialog } from "@/components/PreviewDialog";
import { UserAvatar } from "@/components/UserAvatar";
import { formatBytes } from "@/lib/utils";
import { formatDateTime, useOrgTz } from "@/lib/dates";
import { toastError } from "@/lib/form";
import { useDebouncedValue, useOrganization } from "@/lib/hooks";
import { t } from "@/i18n";

export function CommentsTab({ task }: { task: TaskDetail }) {
  const qc = useQueryClient();
  const tz = useOrgTz();
  const [page, setPage] = useState(1);
  const [body, setBody] = useState("");
  const [toDelete, setToDelete] = useState<string | null>(null);
  const idem = useIdempotencyKey();
  const q = useQuery({ queryKey: ["task", task.id, "comments", page], queryFn: () => tasksApi.comments(task.id, { page, page_size: 50 }) });

  const add = useMutation({
    mutationFn: () => tasksApi.addComment(task.id, body.trim(), idem.get()),
    onSuccess: async () => {
      idem.rotate();
      setBody("");
      await qc.invalidateQueries({ queryKey: ["task", task.id, "comments"] });
      void qc.invalidateQueries({ queryKey: ["tasks"] });
    },
    onError: toastError,
  });
  const del = useMutation({
    mutationFn: (cid: string) => tasksApi.deleteComment(task.id, cid),
    onSuccess: () => {
      setToDelete(null);
      void qc.invalidateQueries({ queryKey: ["task", task.id, "comments"] });
      void qc.invalidateQueries({ queryKey: ["task", task.id, "history"] });
    },
    onError: toastError,
  });
  const tooLong = body.length > 10000;

  return (
    <div className="space-y-4">
      {q.isLoading && <Skeleton className="h-24" />}
      {q.isError && <ErrorState onRetry={() => q.refetch()} />}
      {q.data && q.data.results.length === 0 && <EmptyState title={t("comment.empty")} />}
      <ul className="space-y-4">
        {q.data?.results.map((c) =>
          c.is_deleted ? (
            <li key={c.id} className="rounded-control bg-muted/50 px-3 py-2 text-sm text-muted-foreground italic">
              {t("comment.deleted")}
            </li>
          ) : (
            <li key={c.id} className="flex gap-3">
              <UserAvatar name={c.author.full_name} src={c.author.avatar_url} size={32} />
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2 text-sm">
                  <span className="font-medium">{c.author.full_name}</span>
                  <span className="text-xs text-muted-foreground">{formatDateTime(c.created_at, tz)}</span>
                  {c.can_delete && (
                    <button className="ml-auto rounded p-1 text-muted-foreground hover:bg-muted hover:text-destructive" aria-label={t("comment.delete")} onClick={() => setToDelete(c.id)}>
                      <Trash2 className="size-4" aria-hidden />
                    </button>
                  )}
                </div>
                <p className="mt-0.5 text-sm break-words whitespace-pre-wrap">{c.body}</p>
              </div>
            </li>
          ),
        )}
      </ul>
      {q.data && q.data.count > page * 50 && (
        <Button variant="ghost" size="sm" onClick={() => setPage((p) => p + 1)}>
          {t("common.load_more")}
        </Button>
      )}
      {task.permissions.can_comment && (
        <form
          className="space-y-2 border-t pt-4"
          onSubmit={(e) => {
            e.preventDefault();
            if (body.trim() && !tooLong) add.mutate();
          }}
        >
          <Textarea aria-label={t("comment.new")} placeholder={t("comment.placeholder")} value={body} onChange={(e) => setBody(e.target.value)} />
          {tooLong && <p role="alert" className="text-xs text-destructive">{t("comment.too_long")}</p>}
          <div className="flex justify-end">
            <Button type="submit" size="sm" loading={add.isPending} disabled={!body.trim() || tooLong}>
              {t("comment.send")}
            </Button>
          </div>
        </form>
      )}
      <ConfirmDialog open={!!toDelete} onOpenChange={(o) => !o && setToDelete(null)} title={t("comment.delete_title")} destructive confirmLabel={t("common.delete")} loading={del.isPending} onConfirm={() => toDelete && del.mutate(toDelete)} />
    </div>
  );
}

export function HistoryTab({ task }: { task: TaskDetail }) {
  const [page, setPage] = useState(1);
  const q = useQuery({ queryKey: ["task", task.id, "history", page], queryFn: () => tasksApi.history(task.id, { page, page_size: 50 }) });
  return (
    <div>
      {q.isLoading && <Skeleton className="h-24" />}
      {q.isError && <ErrorState onRetry={() => q.refetch()} />}
      {q.data && q.data.results.length === 0 && <EmptyState title={t("history.empty")} />}
      <ul className="space-y-4">
        {q.data?.results.map((h) => (
          <HistoryEntry key={h.id} actor={h.actor} event={h.event} oldValue={h.old_value} newValue={h.new_value} reason={h.reason} createdAt={h.created_at} />
        ))}
      </ul>
      {q.data && (
        <div className="mt-4 flex gap-2">
          {page > 1 && <Button variant="ghost" size="sm" onClick={() => setPage((p) => p - 1)}>{t("common.prev")}</Button>}
          {q.data.next && <Button variant="ghost" size="sm" onClick={() => setPage((p) => p + 1)}>{t("common.next")}</Button>}
        </div>
      )}
    </div>
  );
}

export function AttachmentsTab({ task }: { task: TaskDetail }) {
  const qc = useQueryClient();
  const tz = useOrgTz();
  const org = useOrganization();
  const [progress, setProgress] = useState<number | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [toDelete, setToDelete] = useState<string | null>(null);
  const idem = useIdempotencyKey();

  const refresh = () => {
    void qc.invalidateQueries({ queryKey: ["task", task.id] });
    void qc.invalidateQueries({ queryKey: ["tasks"] });
  };
  const upload = useMutation({
    mutationFn: (file: File) => tasksApi.uploadAttachment(task.id, file, setProgress, idem.get()),
    onSuccess: () => {
      idem.rotate();
      toast.success(t("attach.uploaded"));
      refresh();
    },
    onError: toastError,
    onSettled: () => setProgress(null),
  });
  const del = useMutation({
    mutationFn: (id: string) => tasksApi.deleteAttachment(task.id, id),
    onSuccess: () => {
      setToDelete(null);
      refresh();
    },
    onError: toastError,
  });
  const download = async (id: string, fallback: string) => {
    try {
      const r = await filesApi.attachmentFile(task.id, id);
      saveBlob(r.blob, r.filename ?? fallback);
    } catch (e) {
      toastError(e);
    }
  };
  const previewing = task.attachments.find((a) => a.id === preview);

  return (
    <div className="space-y-4">
      {task.attachments.length === 0 && <EmptyState title={t("attach.empty")} />}
      <ul className="divide-y divide-border/50 rounded-control border">
        {task.attachments.map((a) => (
          <li key={a.id} className="flex flex-wrap items-center gap-3 px-3 py-2.5">
            <FileText className="size-5 shrink-0 text-muted-foreground" aria-hidden />
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium">{a.original_filename}</p>
              <p className="text-xs text-muted-foreground">
                {formatBytes(a.size)} · {a.uploaded_by.full_name} · {formatDateTime(a.created_at, tz)}
              </p>
            </div>
            {a.can_preview && (
              <Button variant="ghost" size="icon" aria-label={t("common.preview_file", { name: a.original_filename })} onClick={() => setPreview(a.id)}>
                <Eye className="size-4" aria-hidden />
              </Button>
            )}
            <Button variant="ghost" size="icon" aria-label={t("common.download_file", { name: a.original_filename })} onClick={() => void download(a.id, a.original_filename)}>
              <Download className="size-4" aria-hidden />
            </Button>
            {a.can_delete && (
              <Button variant="ghost" size="icon" aria-label={t("common.delete_file", { name: a.original_filename })} onClick={() => setToDelete(a.id)}>
                <Trash2 className="size-4" aria-hidden />
              </Button>
            )}
          </li>
        ))}
      </ul>
      {task.permissions.can_attach && (
        <div className="space-y-2">
          <p className="rounded-control border border-warning/40 bg-warning/10 px-3 py-2 text-sm">{t("attach.warning")}</p>
          <FileDropzone org={org.data} onFile={(f) => upload.mutate(f)} disabled={upload.isPending} progress={progress} />
        </div>
      )}
      {previewing && (
        <PreviewDialog open onOpenChange={(o) => !o && setPreview(null)} title={previewing.original_filename} queryKey={["att", task.id, previewing.id]} load={() => filesApi.attachmentFile(task.id, previewing.id, true)} />
      )}
      <ConfirmDialog open={!!toDelete} onOpenChange={(o) => !o && setToDelete(null)} title={t("attach.delete_title")} destructive confirmLabel={t("common.delete")} loading={del.isPending} onConfirm={() => toDelete && del.mutate(toDelete)} />
    </div>
  );
}

function LinkDocumentDialog({ task, open, onOpenChange }: { task: TaskDetail; open: boolean; onOpenChange: (o: boolean) => void }) {
  const qc = useQueryClient();
  const [search, setSearch] = useState("");
  const q = useDebouncedValue(search, 300);
  const list = useQuery({
    queryKey: ["documents", "picker", task.id, q],
    queryFn: () => documentsApi.list({ min_access: "edit", not_linked_to_task: task.id, search: q, page_size: 20 }),
    enabled: open,
  });
  const link = useMutation({
    mutationFn: (id: string) => tasksApi.linkDocument(task.id, id),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["task", task.id] });
      void qc.invalidateQueries({ queryKey: ["documents", "picker", task.id] });
      toast.success(t("docs.linked"));
    },
    onError: toastError,
  });
  return (
    <Dialog open={open} onOpenChange={onOpenChange} title={t("docs.link_title")} description={t("docs.link_hint")}>
      <div className="space-y-3">
        <Input type="search" aria-label={t("common.search")} placeholder={t("docs.search")} value={search} onChange={(e) => setSearch(e.target.value)} />
        {list.isLoading && <Skeleton className="h-20" />}
        {list.isError && <ErrorState onRetry={() => list.refetch()} />}
        {list.data && list.data.results.length === 0 && <EmptyState title={t("docs.nothing_to_link")} />}
        <ul className="divide-y divide-border/50 rounded-control border">
          {list.data?.results.map((d) => (
            <li key={d.id} className="flex items-center gap-2 px-3 py-2">
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-medium">{d.title}</span>
                <span className="block text-xs text-muted-foreground">{d.category?.name}</span>
              </span>
              <Button size="sm" variant="outline" loading={link.isPending && link.variables === d.id} onClick={() => link.mutate(d.id)}>
                {t("docs.link")}
              </Button>
            </li>
          ))}
        </ul>
      </div>
    </Dialog>
  );
}

export function DocumentsTab({ task }: { task: TaskDetail }) {
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const unlink = useMutation({
    mutationFn: (id: string) => tasksApi.unlinkDocument(task.id, id),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ["task", task.id] }),
    onError: toastError,
  });
  return (
    <div className="space-y-3">
      {task.permissions.can_link_documents && (
        <Button variant="outline" size="sm" onClick={() => setOpen(true)}>
          <Link2 className="size-4" aria-hidden />
          {t("docs.link_title")}
        </Button>
      )}
      {task.linked_documents.length === 0 && <EmptyState title={t("docs.none_linked")} />}
      <ul className="divide-y divide-border/50 rounded-control border">
        {task.linked_documents.map((d) => (
          <li key={d.id} className="flex items-center gap-3 px-3 py-2.5">
            <FileText className="size-5 text-muted-foreground" aria-hidden />
            <Link to={`/documents/document/${d.id}`} className="min-w-0 flex-1 truncate text-sm font-medium text-primary hover:underline">
              {d.title}
            </Link>
            <span className="text-xs text-muted-foreground">{d.category?.name}</span>
            {task.permissions.can_link_documents && (
              <Button variant="ghost" size="icon" aria-label={t("docs.unlink_named", { name: d.title })} onClick={() => unlink.mutate(d.id)}>
                <Unlink className="size-4" aria-hidden />
              </Button>
            )}
          </li>
        ))}
      </ul>
      <LinkDocumentDialog task={task} open={open} onOpenChange={setOpen} />
    </div>
  );
}
