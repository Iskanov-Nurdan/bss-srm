import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { DeadlineIndicator, PriorityBadge, StatusBadge } from "@/components/badges";
import { UserAvatar } from "@/components/UserAvatar";

describe("badges", () => {
  it("StatusBadge и PriorityBadge показывают русские подписи", () => {
    render(
      <>
        <StatusBadge status="on_review" />
        <PriorityBadge priority="critical" />
      </>,
    );
    expect(screen.getByText("На проверке")).toBeInTheDocument();
    expect(screen.getByText("Критичный")).toBeInTheDocument();
  });

  it("DeadlineIndicator: просрочено — красный индикатор", () => {
    render(<DeadlineIndicator deadline="2026-12-01T09:00:00Z" isOverdue status="in_progress" />);
    expect(screen.getByTestId("deadline-overdue")).toBeInTheDocument();
  });

  it("DeadlineIndicator: менее 24 часов — оранжевый индикатор", () => {
    const soon = new Date(Date.now() + 5 * 3600_000).toISOString();
    render(<DeadlineIndicator deadline={soon} isOverdue={false} status="assigned" />);
    expect(screen.getByTestId("deadline-soon")).toBeInTheDocument();
  });

  it("DeadlineIndicator: закрытая задача не подсвечивается, нет срока — подпись", () => {
    const { rerender } = render(<DeadlineIndicator deadline="2026-12-01T09:00:00Z" isOverdue status="done" />);
    expect(screen.queryByTestId("deadline-overdue")).toBeNull();
    rerender(<DeadlineIndicator deadline={null} isOverdue={false} />);
    expect(screen.getByText("Без срока")).toBeInTheDocument();
  });

  it("UserAvatar без картинки показывает инициалы", () => {
    const { container } = render(<UserAvatar name="Иванов Иван" />);
    expect(container.textContent).toBe("ИИ");
  });
});
