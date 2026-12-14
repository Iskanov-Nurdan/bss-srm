import { useState } from "react";
import { Controller, useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { categoriesApi, documentsApi, tasksApi } from "@/api/endpoints";
import { useIdempotencyKey } from "@/api/idempotency";
import { CONFIDENTIALITIES } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input, Select, Textarea } from "@/components/ui/form";
import { FileDropzone } from "@/components/FileDropzone";
import { applyApiErrors } from "@/lib/form";
import { useDebouncedValue, useOrganization } from "@/lib/hooks";
import { formatBytes } from "@/lib/utils";
import { t } from "@/i18n";

const schema = z.object({
  title: z.string().max(255),
  description: z.string().max(5000),
  category_id: z.string().min(1, t("validation.required")),
  confidentiality: z.string(),
  tags: z.string(),
  task_id: z.string(),
  comment: z.string().max(500, t("validation.max_500")),
});
type Values = z.infer<typeof schema>;

function parseTags(s: string): string[] {
  return s
    .split(",")
    .map((x) => x.trim().toLowerCase())
    .filter(Boolean);
}

function TaskSearch({ value, onChange }: { value: string; onChange: (id: string) => void }) {
  const [text, setText] = useState("");
  const q = useDebouncedValue(text.trim(), 300);
  const list = useQuery({ queryKey: ["tasks", "picker", q], queryFn: () => tasksApi.list({ search: q, page_size: 8 }), enabled: q.length >= 2 });
  return (
    <div className="space-y-1.5">
      <Input type="search" aria-label={t("docs.task_search")} placeholder={t("docs.task_search")} value={text} onChange={(e) => setText(e.target.value)} />
      {list.data && list.data.results.length > 0 && (
        <ul className="rounded-control border">
          {list.data.results.map((x) => (
            <li key={x.id}>
              <button type="button" aria-pressed={value === x.id} onClick={() => onChange(value === x.id ? "" : x.id)} className={`w-full px-3 py-1.5 text-left text-sm hover:bg-muted ${value === x.id ? "bg-primary-soft text-primary" : ""}`}>
                T-{x.number} · {x.title}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function Form({ onClose, taskId }: { onClose: () => void; taskId?: string }) {
  const org = useOrganization();
  const qc = useQueryClient();
  const navigate = useNavigate();
  const idem = useIdempotencyKey();
  const [file, setFile] = useState<File | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [progress, setProgress] = useState<number | null>(null);
  const cats = useQuery({ queryKey: ["categories"], queryFn: () => categoriesApi.list() });
  const {
    register,
    control,
    handleSubmit,
    setError,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { title: "", description: "", category_id: "", confidentiality: "", tags: "", task_id: taskId ?? "", comment: "" },
  });

  const onSubmit = async (v: Values) => {
    if (!file) return setFileError(t("validation.required"));
    const fd = new FormData();
    fd.append("file", file);
    if (v.title.trim()) fd.append("title", v.title.trim());
    if (v.description.trim()) fd.append("description", v.description.trim());
    fd.append("category_id", v.category_id);
    if (v.confidentiality) fd.append("confidentiality", v.confidentiality);
    parseTags(v.tags).forEach((tag) => fd.append("tags", tag));
    if (v.task_id) fd.append("task_id", v.task_id);
    if (v.comment.trim()) fd.append("comment", v.comment.trim());
    try {
      const doc = await documentsApi.upload(fd, setProgress, idem.get());
      idem.rotate();
      toast.success(t("docs.uploaded"));
      void qc.invalidateQueries({ queryKey: ["documents"] });
      void qc.invalidateQueries({ queryKey: ["categories"] });
      if (v.task_id) void qc.invalidateQueries({ queryKey: ["task", v.task_id] });
      onClose();
      navigate(`/documents/document/${doc.id}`);
    } catch (e) {
      setProgress(null);
      const fe = (e as { details?: Record<string, unknown> }).details?.file;
      if (fe) setFileError(Array.isArray(fe) ? fe.join(" ") : String(fe));
      applyApiErrors<Values>(e, setError);
    }
  };

  return (
    <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
      <div>
        {file ? (
          <div className="flex items-center justify-between rounded-control border px-3 py-2 text-sm">
            <span className="truncate">
              {file.name} · {formatBytes(file.size)}
            </span>
            <Button variant="ghost" size="sm" onClick={() => setFile(null)}>
              {t("common.change")}
            </Button>
          </div>
        ) : (
          <FileDropzone org={org.data} onFile={(f) => { setFile(f); setFileError(null); }} />
        )}
        {progress != null && <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-muted" role="progressbar" aria-valuenow={Math.round(progress * 100)} aria-valuemin={0} aria-valuemax={100}><div className="h-full bg-primary" style={{ width: `${progress * 100}%` }} /></div>}
        {fileError && <p role="alert" className="mt-1.5 text-xs text-destructive">{fileError}</p>}
      </div>
      <Field label={t("docs.title")} error={errors.title?.message} hint={t("docs.title_hint")}>
        {(p) => <Input {...p} {...register("title")} />}
      </Field>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label={t("docs.category")} required error={errors.category_id?.message}>
          {(p) => (
            <Select
              {...p}
              {...register("category_id", {
                onChange: (e) => {
                  const c = cats.data?.find((x) => x.id === e.target.value);
                  if (c) setValue("confidentiality", c.default_confidentiality);
                },
              })}
            >
              <option value="">{t("common.choose")}</option>
              {cats.data?.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.department ? `${c.department.name} / ` : ""}
                  {c.name}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label={t("docs.confidentiality")} error={errors.confidentiality?.message}>
          {(p) => (
            <Select {...p} {...register("confidentiality")}>
              <option value="">{t("docs.conf_default")}</option>
              {CONFIDENTIALITIES.map((c) => (
                <option key={c} value={c}>
                  {t(`conf.${c}`)}
                </option>
              ))}
            </Select>
          )}
        </Field>
      </div>
      <Field label={t("docs.tags")} error={errors.tags?.message} hint={t("docs.tags_hint")}>
        {(p) => <Input {...p} {...register("tags")} />}
      </Field>
      <Field label={t("docs.description")} error={errors.description?.message}>
        {(p) => <Textarea {...p} {...register("description")} />}
      </Field>
      {!taskId && (
        <Field label={t("docs.link_task")}>
          {() => <Controller control={control} name="task_id" render={({ field }) => <TaskSearch value={field.value} onChange={field.onChange} />} />}
        </Field>
      )}
      <div className="flex flex-wrap justify-end gap-2">
        <Button variant="outline" onClick={onClose}>
          {t("common.cancel")}
        </Button>
        <Button type="submit" loading={isSubmitting}>
          {t("docs.upload")}
        </Button>
      </div>
    </form>
  );
}

export function UploadDialog({ open, onOpenChange, taskId }: { open: boolean; onOpenChange: (o: boolean) => void; taskId?: string }) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange} title={t("docs.upload_title")} className="max-w-xl">
      {open && <Form onClose={() => onOpenChange(false)} taskId={taskId} />}
    </Dialog>
  );
}
