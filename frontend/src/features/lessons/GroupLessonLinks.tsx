import { Link } from "react-router-dom";
import { ClipboardList, Presentation } from "lucide-react";
import { useCanAnywhere } from "@/lib/hooks";
import { t } from "@/i18n";

const cls = "inline-flex min-h-11 items-center gap-2 rounded-full border bg-card px-4 text-sm font-medium hover:bg-muted";

/** Переходы с карточки группы к занятиям и оценкам. */
export function GroupLessonLinks({ groupId }: { groupId: string }) {
  const lessons = useCanAnywhere("education.lessons.view");
  const grades = useCanAnywhere("education.grades.view");
  if (!lessons && !grades) return null;
  return (
    <nav className="flex flex-wrap gap-2">
      {lessons && (
        <Link className={cls} to={`/education/lessons?group=${groupId}&from=all&to=all`}>
          <Presentation className="size-4" aria-hidden />
          {t("grades.group_lessons")}
        </Link>
      )}
      {grades && (
        <Link className={cls} to={`/education/groups/group/${groupId}/grades`}>
          <ClipboardList className="size-4" aria-hidden />
          {t("grades.title")}
        </Link>
      )}
    </nav>
  );
}
