import type { TaskBoard, TaskBoardItem, TaskStatus, TransitionOption } from "@/api/types";

/** Допустимая колонка — та, чей статус совпадает с to_status одного из allowed_transitions карточки. */
export function findTransition(card: Pick<TaskBoardItem, "allowed_transitions">, status: TaskStatus): TransitionOption | undefined {
  return card.allowed_transitions?.find((o) => o.to_status === status);
}

export function canDropTo(card: Pick<TaskBoardItem, "allowed_transitions" | "status">, status: TaskStatus): boolean {
  return card.status !== status && !!findTransition(card, status);
}

/** Оптимистичный перенос карточки между колонками в кэше board. */
export function moveCard(board: TaskBoard, cardId: string, to: TaskStatus): TaskBoard {
  let moved: TaskBoardItem | undefined;
  const columns = board.columns.map((c) => {
    const found = c.results.find((x) => x.id === cardId);
    if (!found) return c;
    moved = found;
    return { ...c, count: Math.max(0, c.count - 1), results: c.results.filter((x) => x.id !== cardId) };
  });
  if (!moved) return board;
  const card = { ...moved, status: to };
  return {
    ...board,
    columns: columns.map((c) => (c.status === to ? { ...c, count: c.count + 1, results: [card, ...c.results] } : c)),
  };
}
