import type { ApiError } from "@/api/errors";
import { describeError } from "@/lib/form";
import { t } from "@/i18n";

const list = (v: unknown): string[] => (Array.isArray(v) ? v.map(String) : typeof v === "string" ? [v] : []);

/** Ошибка действия над чек-листом (§21): сообщение сервера и то, что именно мешает. */
export function ActionError({ error }: { error: ApiError }) {
  const items = list(error.details.items);
  const openTasks = list(error.details.open_tasks);
  return (
    <div role="alert" className="space-y-1 rounded-xl bg-destructive/10 px-4 py-3 text-sm text-destructive">
      <p>{describeError(error)}</p>
      {openTasks.length > 0 && <p>{t("hr.error.open_tasks", { count: openTasks[0] })}</p>}
      {items.length > 0 && (
        <>
          <p>{t("hr.error.items")}</p>
          <ul className="list-disc pl-5">
            {items.map((i) => (
              <li key={i} className="[overflow-wrap:anywhere]">
                {i}
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
