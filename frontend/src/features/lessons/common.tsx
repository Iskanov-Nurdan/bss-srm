import { useQuery } from "@tanstack/react-query";
import { lessonsApi, type Lesson, type LessonStatus } from "@/api/lessons";
import { Badge } from "@/components/ui/misc";
import { formatDateTime } from "@/lib/dates";
import { useCanAnywhere } from "@/lib/hooks";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";

const TONE: Record<LessonStatus, string> = {
  planned: "bg-info/15 text-info",
  held: "bg-success/15 text-success",
  cancelled: "bg-destructive/15 text-destructive",
  rescheduled: "bg-muted text-muted-foreground",
};

export function LessonBadge({ status }: { status: LessonStatus }) {
  return <Badge className={cn("whitespace-nowrap", TONE[status])}>{t(`lesson.status.${status}`)}</Badge>;
}

/** «12.12.2026 18:00–19:30» в поясе организации. */
export function lessonWhen(l: Pick<Lesson, "starts_at" | "ends_at">, tz: string) {
  return `${formatDateTime(l.starts_at, tz)}–${formatDateTime(l.ends_at, tz, "HH:mm")}`;
}

export function useLessonCan() {
  return {
    create: useCanAnywhere("education.lessons.create"),
    update: useCanAnywhere("education.lessons.update"),
    archive: useCanAnywhere("education.lessons.archive"),
    /** Замена преподавателя и смена аудитории - только менеджер обучения. */
    manage: useCanAnywhere("education.groups.manage"),
    teachers: useCanAnywhere("education.teachers.view"),
    rooms: useCanAnywhere("education.classrooms.view"),
  };
}

export function useTeachers(enabled = true) {
  const can = useCanAnywhere("education.teachers.view");
  return useQuery({
    queryKey: ["teachers", "active"],
    queryFn: () => lessonsApi.teachers({ is_active: true, page_size: 100 }),
    enabled: enabled && can,
    staleTime: 60_000,
  });
}

export function useRooms(branchId: string | undefined, enabled = true) {
  const can = useCanAnywhere("education.classrooms.view");
  return useQuery({
    queryKey: ["rooms", branchId],
    queryFn: () => lessonsApi.rooms({ branch: branchId, is_active: true, page_size: 100 }),
    enabled: enabled && can && !!branchId,
    staleTime: 60_000,
  });
}
