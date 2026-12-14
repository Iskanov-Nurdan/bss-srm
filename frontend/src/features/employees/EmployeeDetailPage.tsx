import { useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Camera, KeyRound, Mail, Pencil, ShieldOff, ShieldCheck } from "lucide-react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";
import { authApi, usersApi } from "@/api/endpoints";
import { useAuthStore } from "@/stores/auth";
import { isApiError } from "@/api/errors";
import type { UserDetail } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input, Textarea } from "@/components/ui/form";
import { Badge, Card, ErrorState, PageLoader } from "@/components/ui/misc";
import { Tabs } from "@/components/ui/tabs";
import { ConfirmDialog } from "@/components/dialogs";
import { UserAvatar } from "@/components/UserAvatar";
import { formatDateTime, formatPlainDate, useOrgTz } from "@/lib/dates";
import { applyApiErrors, toastError } from "@/lib/form";
import { useCan, useDocumentTitle, useMe, useOrganization, useUrlState } from "@/lib/hooks";
import { extOf } from "@/lib/utils";
import { AccessPanel, ActivityPanel, StatsPanel, TasksPanel } from "./EmployeeTabs";
import { UserFormDialog } from "./UserFormDialog";
import { t } from "@/i18n";

type Tab = "profile" | "stats" | "activity" | "access";

const pwSchema = z.object({ new_password: z.string().min(8, t("validation.password_min")) });

function ResetPasswordDialog({ user, open, onOpenChange }: { user: UserDetail; open: boolean; onOpenChange: (o: boolean) => void }) {
  const {
    register,
    handleSubmit,
    setError,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<z.infer<typeof pwSchema>>({ resolver: zodResolver(pwSchema) });
  return (
    <Dialog open={open} onOpenChange={onOpenChange} title={t("emp.reset_password")} description={t("emp.reset_password_hint")}>
      <form
        noValidate
        className="space-y-4"
        onSubmit={handleSubmit(async (v) => {
          try {
            await usersApi.resetPassword(user.id, v.new_password);
            toast.success(t("emp.password_reset_ok"));
            reset();
            onOpenChange(false);
          } catch (e) {
            applyApiErrors(e, setError);
          }
        })}
      >
        <Field label={t("emp.temp_password")} required error={errors.new_password?.message}>
          {(p) => <Input {...p} type="password" autoComplete="new-password" {...register("new_password")} />}
        </Field>
        <div className="flex flex-wrap justify-end gap-2">
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            {t("common.cancel")}
          </Button>
          <Button type="submit" loading={isSubmitting}>
            {t("emp.reset_password")}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}

function Info({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-xs font-medium text-muted-foreground">{label}</dt>
      <dd className="mt-0.5 text-sm break-words">{children || "—"}</dd>
    </div>
  );
}

export default function EmployeeDetailPage() {
  const { id = "" } = useParams();
  const me = useMe();
  const tz = useOrgTz();
  const qc = useQueryClient();
  const org = useOrganization();
  const canView = useCan("users.view");
  const url = useUrlState({ tab: "profile" });
  const tab = url.get("tab") as Tab;
  const [editOpen, setEditOpen] = useState(false);
  const [resetOpen, setResetOpen] = useState(false);
  const [activeOpen, setActiveOpen] = useState(false);
  const [reason, setReason] = useState("");
  const [openTasks, setOpenTasks] = useState<number | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);

  const q = useQuery({ queryKey: ["user", id], queryFn: () => usersApi.get(id), enabled: canView || id === me.id });
  const u = q.data;
  useDocumentTitle(u?.full_name ?? t("nav.employees"));

  const canManageUsers = useCan("users.manage");
  const invite = useMutation({
    mutationFn: () => usersApi.invite(id),
    onSuccess: () => toast.success(t("emp.invite_sent")),
    onError: (e) => {
      if (isApiError(e) && e.code === "already_accepted") {
        toast.info(t("emp.invite_already_accepted"));
        void qc.invalidateQueries({ queryKey: ["user", id] });
        return;
      }
      toastError(e);
    },
  });

  const setActive = useMutation({
    mutationFn: (active: boolean) => usersApi.setActive(id, { is_active: active, reason: reason.trim() || undefined }),
    onSuccess: (res) => {
      qc.setQueryData(["user", id], res);
      void qc.invalidateQueries({ queryKey: ["users"] });
      setActiveOpen(false);
      setReason("");
      if (res.open_tasks_count) setOpenTasks(res.open_tasks_count);
      toast.success(res.is_active ? t("emp.activated") : t("emp.deactivated"));
    },
    onError: toastError,
  });
  const avatar = useMutation({
    mutationFn: async (file: File | null) => (file ? usersApi.uploadAvatar(id, file) : usersApi.deleteAvatar(id)),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["user", id] });
      if (id === me.id) void authApi.me().then((m) => useAuthStore.getState().setMe(m));
      toast.success(t("common.saved"));
    },
    onError: toastError,
  });

  if (q.isLoading) return <PageLoader />;
  if (q.isError || !u)
    return (
      <Card>
        <ErrorState message={isApiError(q.error) && q.error.status === 404 ? t("emp.not_found") : undefined} onRetry={() => q.refetch()} />
      </Card>
    );

  const canAvatar = u.can_edit || u.id === me.id;
  const onFile = (f: File | undefined) => {
    if (!f) return;
    const max = (org.data?.avatar_max_size_mb ?? 5) * 1024 * 1024;
    if (!["png", "jpg", "jpeg", "webp"].includes(extOf(f.name))) return toast.error(t("emp.avatar_format"));
    if (f.size > max) return toast.error(t("file.too_big", { name: f.name, max: org.data?.avatar_max_size_mb ?? 5 }));
    avatar.mutate(f);
  };

  const tabs: { value: Tab; label: string }[] = [
    { value: "profile", label: t("emp.tab_profile") },
    { value: "stats", label: t("emp.tab_stats") },
    { value: "activity", label: t("emp.tab_activity") },
    ...(u.can_manage_access ? [{ value: "access" as Tab, label: t("emp.tab_access") }] : []),
  ];

  return (
    <div className="space-y-5">
      <Link to="/employees" className="inline-flex min-h-11 items-center gap-1 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4" aria-hidden />
        {t("nav.employees")}
      </Link>
      <Card className="flex flex-wrap items-center gap-5 p-5">
        <div className="relative">
          <UserAvatar name={u.full_name} src={u.avatar_url} size={80} />
          {canAvatar && (
            <>
              <button className="absolute -right-1 -bottom-1 rounded-full border bg-card p-1.5 shadow hover:bg-muted max-md:-right-3 max-md:-bottom-3 max-md:flex max-md:size-11 max-md:items-center max-md:justify-center" aria-label={t("emp.change_avatar")} onClick={() => fileInput.current?.click()}>
                <Camera className="size-4" aria-hidden />
              </button>
              <input ref={fileInput} type="file" accept="image/png,image/jpeg,image/webp" className="sr-only" tabIndex={-1} aria-label={t("emp.change_avatar")} onChange={(e) => { onFile(e.target.files?.[0]); e.target.value = ""; }} />
            </>
          )}
        </div>
        <div className="min-w-0 flex-1">
          <h1 className="text-2xl font-semibold tracking-tight">{u.full_name}</h1>
          <p className="text-sm text-muted-foreground">{[u.position, u.department?.name].filter(Boolean).join(" · ")}</p>
          <div className="mt-2 flex flex-wrap gap-2">
            <Badge>{u.role.name}</Badge>
            {u.is_active ? <Badge className="border-success/30 bg-success/10 text-success">{t("emp.active")}</Badge> : <Badge className="border-destructive/30 bg-destructive/10 text-destructive">{t("emp.blocked")}</Badge>}
          </div>
        </div>
        {u.can_edit && (
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" size="sm" onClick={() => setEditOpen(true)}>
              <Pencil className="size-4" aria-hidden />
              {t("common.edit")}
            </Button>
            <Button variant="outline" size="sm" onClick={() => setResetOpen(true)}>
              <KeyRound className="size-4" aria-hidden />
              {t("emp.reset_password")}
            </Button>
            {u.id !== me.id && (
              <Button variant={u.is_active ? "outline" : "secondary"} size="sm" onClick={() => setActiveOpen(true)}>
                {u.is_active ? <ShieldOff className="size-4" aria-hidden /> : <ShieldCheck className="size-4" aria-hidden />}
                {u.is_active ? t("emp.block") : t("emp.activate")}
              </Button>
            )}
            {u.avatar_url && (
              <Button variant="ghost" size="sm" onClick={() => avatar.mutate(null)}>
                {t("emp.remove_avatar")}
              </Button>
            )}
          </div>
        )}
        {u.invite_pending && canManageUsers && (
          <div className="flex max-w-full min-w-0 flex-wrap items-center gap-2">
            <Badge className="border-warning/40 bg-warning/10 text-warning">{t("emp.invite_pending")}</Badge>
            <Button variant="outline" size="sm" className="h-auto min-h-11 max-w-full py-2 whitespace-normal md:min-h-9" loading={invite.isPending} onClick={() => invite.mutate()}>
              <Mail className="size-4" aria-hidden />
              {t("emp.invite_resend")}
            </Button>
          </div>
        )}
      </Card>
      {openTasks != null && (
        <div role="alert" className="rounded-control border border-warning/40 bg-warning/10 px-4 py-3 text-sm">
          {t("emp.open_tasks_warning", { count: openTasks })}{" "}
          <Link className="font-medium text-primary hover:underline" to={`/tasks/all?assignee=${u.id}`}>
            {t("emp.open_tasks_link")}
          </Link>
        </div>
      )}
      <Tabs label={t("emp.sections")} items={tabs} value={tab} onChange={(v) => url.set({ tab: v })} />
      {tab === "profile" && (
        <div className="space-y-5">
          <Card className="p-5">
            <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              <Info label={t("auth.email")}>{u.email}</Info>
              <Info label={t("emp.phone")}>{u.phone}</Info>
              <Info label={t("emp.position")}>{u.position}</Info>
              <Info label={t("task.department")}>{u.department?.name}</Info>
              <Info label={t("emp.company")}>{u.company?.name}</Info>
              <Info label={t("emp.branch")}>{u.branch?.name}</Info>
              <Info label={t("emp.manager")}>{u.manager ? <Link className="text-primary hover:underline" to={`/employees/employee/${u.manager.id}`}>{u.manager.full_name}</Link> : null}</Info>
              <Info label={t("emp.hire_date")}>{u.hire_date ? formatPlainDate(u.hire_date) : null}</Info>
              <Info label={t("emp.last_login")}>{u.last_login ? formatDateTime(u.last_login, tz) : null}</Info>
              <Info label={t("emp.date_joined")}>{formatDateTime(u.date_joined, tz)}</Info>
              {u.supervised_departments.length > 0 && <Info label={t("emp.supervised")}>{u.supervised_departments.map((d) => d.name).join(", ")}</Info>}
            </dl>
          </Card>
          <TasksPanel user={u} />
        </div>
      )}
      {tab === "stats" && <StatsPanel user={u} />}
      {tab === "activity" && <ActivityPanel user={u} />}
      {tab === "access" && u.can_manage_access && <AccessPanel user={u} />}

      {u.can_edit && <UserFormDialog open={editOpen} onOpenChange={setEditOpen} user={u} />}
      {u.can_edit && <ResetPasswordDialog user={u} open={resetOpen} onOpenChange={setResetOpen} />}
      <ConfirmDialog
        open={activeOpen}
        onOpenChange={setActiveOpen}
        title={u.is_active ? t("emp.block_title", { name: u.full_name }) : t("emp.activate_title", { name: u.full_name })}
        description={u.is_active ? t("emp.block_text") : undefined}
        destructive={u.is_active}
        confirmLabel={u.is_active ? t("emp.block") : t("emp.activate")}
        loading={setActive.isPending}
        onConfirm={() => setActive.mutate(!u.is_active)}
      >
        <Field label={t("emp.reason_optional")}>{(p) => <Textarea {...p} value={reason} onChange={(e) => setReason(e.target.value)} />}</Field>
      </ConfirmDialog>
    </div>
  );
}
