import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";
import { toast } from "sonner";
import { auditApi, documentsApi } from "@/api/endpoints";
import { isApiError } from "@/api/errors";
import { ACCESS_LEVELS, CONFIDENTIALITIES, type AccessLevel, type Confidentiality, type DocumentDetail } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input, Select, Textarea } from "@/components/ui/form";
import { Badge, EmptyState, ErrorState, Skeleton } from "@/components/ui/misc";
import { StaleDataDialog } from "@/components/dialogs";
import { UserIdPicker } from "@/components/UserPicker";
import { formatDateTime, useOrgTz } from "@/lib/dates";
import { applyApiErrors, toastError } from "@/lib/form";
import { useOrganization } from "@/lib/hooks";
import { t } from "@/i18n";

export function VersionDialog({ doc, open, onOpenChange }: { doc: DocumentDetail; open: boolean; onOpenChange: (o: boolean) => void }) {
  const qc = useQueryClient();
  const org = useOrganization();
  const [file, setFile] = useState<File | null>(null);
  const [comment, setComment] = useState("");
  const [progress, setProgress] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const up = useMutation({
    mutationFn: () => documentsApi.uploadVersion(doc.id, file!, comment.trim(), setProgress),
    onSuccess: () => {
      toast.success(t("docs.version_uploaded"));
      void qc.invalidateQueries({ queryKey: ["document", doc.id] });
      void qc.invalidateQueries({ queryKey: ["documents"] });
      setFile(null);
      setComment("");
      setProgress(null);
      onOpenChange(false);
    },
    onError: (e) => {
      setProgress(null);
      toastError(e);
    },
  });
  const check = (f: File) => {
    const o = org.data;
    if (o && f.size > o.file_max_size_mb * 1024 * 1024) return setError(t("file.too_big", { name: f.name, max: o.file_max_size_mb }));
    setError(null);
    setFile(f);
  };
  return (
    <Dialog open={open} onOpenChange={onOpenChange} title={t("docs.new_version")}>
      <form
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          if (file) up.mutate();
          else setError(t("validation.required"));
        }}
      >
        <Field label={t("file.choose")} required error={error ?? undefined}>
          {(p) => (
            <Input
              {...p}
              type="file"
              accept={org.data?.allowed_extensions.map((x) => `.${x}`).join(",")}
              onChange={(e) => e.target.files?.[0] && check(e.target.files[0])}
            />
          )}
        </Field>
        <Field label={t("docs.version_comment")} error={comment.length > 500 ? t("validation.max_500") : undefined}>
          {(p) => <Textarea {...p} value={comment} onChange={(e) => setComment(e.target.value)} />}
        </Field>
        {progress != null && (
          <div className="h-1.5 overflow-hidden rounded-full bg-muted" role="progressbar" aria-valuenow={Math.round(progress * 100)} aria-valuemin={0} aria-valuemax={100}>
            <div className="h-full bg-primary" style={{ width: `${progress * 100}%` }} />
          </div>
        )}
        <div className="flex flex-wrap justify-end gap-2">
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            {t("common.cancel")}
          </Button>
          <Button type="submit" loading={up.isPending} disabled={comment.length > 500}>
            {t("docs.upload")}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}

export function EditDocumentDialog({ doc, open, onOpenChange }: { doc: DocumentDetail; open: boolean; onOpenChange: (o: boolean) => void }) {
  const qc = useQueryClient();
  const [title, setTitle] = useState(doc.title);
  const [description, setDescription] = useState(doc.description);
  const [tags, setTags] = useState(doc.tags.join(", "));
  const [stale, setStale] = useState(false);
  const [errs, setErrs] = useState<Record<string, string>>({});
  const save = useMutation({
    mutationFn: () =>
      documentsApi.patch(doc.id, {
        title: title.trim(),
        description,
        tags: tags
          .split(",")
          .map((x) => x.trim().toLowerCase())
          .filter(Boolean),
        expected_updated_at: doc.updated_at,
      }),
    onSuccess: (d) => {
      qc.setQueryData(["document", doc.id], d);
      void qc.invalidateQueries({ queryKey: ["documents"] });
      toast.success(t("common.saved"));
      onOpenChange(false);
    },
    onError: (e) => {
      if (isApiError(e) && e.code === "stale_data") return setStale(true);
      if (isApiError(e) && e.code === "validation_error") {
        setErrs(Object.fromEntries(Object.entries(e.details).map(([k, v]) => [k, Array.isArray(v) ? v.join(" ") : String(v)])));
      }
      applyApiErrors(e);
    },
  });
  return (
    <>
      <Dialog open={open} onOpenChange={onOpenChange} title={t("docs.edit")}>
        <form
          className="space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            save.mutate();
          }}
        >
          <Field label={t("docs.title")} required error={!title.trim() ? t("validation.required") : errs.title}>
            {(p) => <Input {...p} value={title} onChange={(e) => setTitle(e.target.value)} maxLength={255} />}
          </Field>
          <Field label={t("docs.tags")} hint={t("docs.tags_hint")} error={errs.tags}>
            {(p) => <Input {...p} value={tags} onChange={(e) => setTags(e.target.value)} />}
          </Field>
          <Field label={t("docs.description")}>{(p) => <Textarea {...p} value={description} onChange={(e) => setDescription(e.target.value)} />}</Field>
          <div className="flex flex-wrap justify-end gap-2">
            <Button variant="outline" onClick={() => onOpenChange(false)}>
              {t("common.cancel")}
            </Button>
            <Button type="submit" loading={save.isPending} disabled={!title.trim()}>
              {t("common.save")}
            </Button>
          </div>
        </form>
      </Dialog>
      <StaleDataDialog
        open={stale}
        onClose={() => setStale(false)}
        onRefresh={() => {
          setStale(false);
          void qc.invalidateQueries({ queryKey: ["document", doc.id] });
          onOpenChange(false);
        }}
      />
    </>
  );
}

export function AccessTab({ doc }: { doc: DocumentDetail }) {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["document", doc.id, "access"], queryFn: () => documentsApi.access(doc.id) });
  const [conf, setConf] = useState<Confidentiality | null>(null);
  const [rows, setRows] = useState<{ key: string; user_id: string; level: AccessLevel }[] | null>(null);
  const known = q.data?.grants.map((g) => g.user) ?? [];
  const confValue = conf ?? q.data?.confidentiality ?? doc.confidentiality;
  const grants = rows ?? q.data?.grants.map((g) => ({ key: g.id, user_id: g.user.id, level: g.level })) ?? [];

  const save = useMutation({
    mutationFn: () =>
      documentsApi.putAccess(doc.id, {
        confidentiality: doc.permissions.can_change_confidentiality ? confValue : undefined,
        grants: grants.filter((g) => g.user_id).map((g) => ({ user_id: g.user_id, level: g.level })),
      }),
    onSuccess: () => {
      toast.success(t("common.saved"));
      setConf(null);
      setRows(null);
      void qc.invalidateQueries({ queryKey: ["document", doc.id] });
      void qc.invalidateQueries({ queryKey: ["audit"] });
    },
    onError: (e) => applyApiErrors(e),
  });
  if (q.isLoading) return <Skeleton className="h-32" />;
  if (q.isError) return <ErrorState onRetry={() => q.refetch()} />;
  return (
    <div className="space-y-5">
      {doc.permissions.can_change_confidentiality && (
        <label className="block max-w-xs text-sm font-medium">
          {t("docs.confidentiality")}
          <Select className="mt-1.5" value={confValue} onChange={(e) => setConf(e.target.value as Confidentiality)}>
            {CONFIDENTIALITIES.map((c) => (
              <option key={c} value={c}>
                {t(`conf.${c}`)}
              </option>
            ))}
          </Select>
        </label>
      )}
      <div>
        <h3 className="mb-2 text-sm font-semibold">{t("docs.personal_grants")}</h3>
        <div className="space-y-2">
          {grants.length === 0 && <p className="text-sm text-muted-foreground">{t("cat.no_grants")}</p>}
          {grants.map((g) => (
            <div key={g.key} className="flex flex-wrap items-start gap-2">
              <div className="min-w-48 flex-1">
                <UserIdPicker value={g.user_id ? [g.user_id] : []} known={known} onChange={(ids) => setRows(grants.map((x) => (x.key === g.key ? { ...x, user_id: ids[0] ?? "" } : x)))} />
              </div>
              <Select aria-label={t("docs.access_level")} className="w-36" value={g.level} onChange={(e) => setRows(grants.map((x) => (x.key === g.key ? { ...x, level: e.target.value as AccessLevel } : x)))}>
                {ACCESS_LEVELS.map((l) => (
                  <option key={l} value={l}>
                    {t(`level.${l}`)}
                  </option>
                ))}
              </Select>
              <Button variant="ghost" size="icon" aria-label={t("common.delete")} onClick={() => setRows(grants.filter((x) => x.key !== g.key))}>
                <Trash2 className="size-4" aria-hidden />
              </Button>
            </div>
          ))}
          <Button variant="outline" size="sm" onClick={() => setRows([...grants, { key: crypto.randomUUID(), user_id: "", level: "view" }])}>
            {t("cat.add_user")}
          </Button>
        </div>
      </div>
      <div>
        <h3 className="mb-2 text-sm font-semibold">{t("docs.inherited")}</h3>
        {q.data && q.data.inherited.length === 0 ? (
          <p className="text-sm text-muted-foreground">—</p>
        ) : (
          <ul className="divide-y divide-border/50 rounded-control border text-sm">
            {q.data?.inherited.map((i, idx) => (
              <li key={idx} className="flex flex-wrap items-center gap-2 px-3 py-2">
                <Badge>{t(`inherited.${i.source}`)}</Badge>
                <span className="min-w-0 flex-1">{i.user?.full_name ?? i.department?.name ?? i.description}</span>
                <span className="text-muted-foreground">{t(`level.${i.level}`)}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
      <Button loading={save.isPending} onClick={() => save.mutate()}>
        {t("common.save")}
      </Button>
    </div>
  );
}

export function DocumentHistoryTab({ doc }: { doc: DocumentDetail }) {
  const tz = useOrgTz();
  const q = useQuery({ queryKey: ["audit", "document", doc.id], queryFn: () => auditApi.list({ object_type: "document", object_id: doc.id, page_size: 50 }) });
  if (q.isLoading) return <Skeleton className="h-24" />;
  if (q.isError) return <ErrorState onRetry={() => q.refetch()} />;
  if (!q.data?.results.length) return <EmptyState title={t("history.empty")} />;
  return (
    <ul className="divide-y divide-border/50 text-sm">
      {q.data.results.map((a) => (
        <li key={a.id} className="flex flex-wrap items-center gap-2 py-2.5">
          <span className="font-medium">{t(`audit.action.${a.action}`)}</span>
          {a.is_masked && <Badge>{t("audit.masked")}</Badge>}
          <span className="text-muted-foreground">
            {a.actor?.full_name ?? a.actor_email} · {formatDateTime(a.created_at, tz)}
          </span>
        </li>
      ))}
    </ul>
  );
}
