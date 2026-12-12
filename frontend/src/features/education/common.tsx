import { useQuery } from "@tanstack/react-query";
import { workforceApi } from "@/api/workforce";
import type { EnrollmentStatus, GroupStatus, StudentStatus } from "@/api/education";
import { Badge } from "@/components/ui/misc";
import { useCan, useCanAnywhere } from "@/lib/hooks";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";

const TONE: Record<string, string> = {
  applicant: "bg-info/15 text-info",
  planned: "bg-info/15 text-info",
  active: "bg-success/15 text-success",
  paused: "bg-warning/20 text-warning",
  graduated: "bg-primary-soft text-primary",
  completed: "bg-primary-soft text-primary",
  finished: "bg-primary-soft text-primary",
  expelled: "bg-destructive/15 text-destructive",
  dropped: "bg-destructive/15 text-destructive",
  cancelled: "bg-muted text-muted-foreground",
  archived: "bg-muted text-muted-foreground",
};

export function EduBadge({ kind, status }: { kind: "student" | "group" | "enrollment"; status: StudentStatus | GroupStatus | EnrollmentStatus }) {
  return <Badge className={cn("whitespace-nowrap", TONE[status])}>{t(`edu.${kind}.status.${status}` as never)}</Badge>;
}

export const STUDENT_TRANSITIONS: Record<StudentStatus, StudentStatus[]> = {
  applicant: ["active"],
  active: ["paused", "graduated", "expelled"],
  paused: ["active"],
  graduated: ["archived"],
  expelled: ["archived"],
  archived: [],
};

export const GROUP_TRANSITIONS: Record<GroupStatus, GroupStatus[]> = {
  planned: ["active", "cancelled"],
  active: ["finished", "cancelled"],
  finished: [],
  cancelled: [],
};

/** Филиалы (GET /branches/ доступен любому авторизованному). */
export function useBranches() {
  return useQuery({ queryKey: ["branches", "active"], queryFn: () => workforceApi.branches({ is_active: true }), staleTime: 5 * 60_000 });
}

export function useEduCan() {
  const enrollCreate = useCanAnywhere("education.enrollments.create");
  const enrollManage = useCanAnywhere("education.enrollments.manage");
  return {
    createStudent: useCanAnywhere("education.students.create"),
    updateStudent: useCanAnywhere("education.students.update"),
    // каталог курсов общий для организации: право, выданное только на филиал, backend не принимает
    manageCourses: useCan("education.courses.manage"),
    manageGroups: useCanAnywhere("education.groups.manage"),
    // «Зачислить» — по education.enrollments.create; пока право не выдано бэкендом, достаточно manage
    enroll: enrollCreate || enrollManage,
    closeEnrollment: enrollManage,
    /** Цена, отличная от цены курса, требует education.enrollments.manage. */
    setPrice: enrollManage,
  };
}

export const money = (v: string | number) => `${Number(v).toLocaleString("ru-RU", { maximumFractionDigits: 2 })} KGS`;
