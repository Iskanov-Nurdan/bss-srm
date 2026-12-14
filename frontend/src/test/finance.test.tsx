import { describe, expect, it } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import InvoicesPage from "@/features/finance/InvoicesPage";
import { StudentPayments } from "@/features/finance/StudentPayments";
import { allocateOldest } from "@/features/finance/common";
import type { EduEnrollment } from "@/api/education";
import type { Invoice } from "@/api/finance";
import type { PermissionCode } from "@/api/types";
import { server } from "./server";
import { makeMe } from "./factories";
import { api, pickOption, renderApp } from "./utils";

const me = (...p: PermissionCode[]) => makeMe({ permissions: [], scoped_permissions: p });
const page = <T,>(results: T[]) => ({ count: results.length, next: null, previous: null, results });
const invoice = (over: Partial<Invoice> = {}): Invoice => ({
  id: "i1",
  number: "INV-2026-000001",
  company_id: "c1",
  branch_id: "b1",
  direction: "outgoing",
  person_id: "p1",
  person_name: "Асанова Айгуль",
  party_name: null,
  student_id: "s1",
  issued_on: "2026-12-01",
  due_on: "2026-12-20",
  total: "100.10",
  paid_total: "0.00",
  balance_due: "100.10",
  status: "issued",
  created_at: "2026-12-01T09:00:00Z",
  ...over,
});
const second = invoice({ id: "i2", number: "INV-2026-000002", due_on: "2027-01-20" });
const payment = (over = {}) => ({
  id: "pay1",
  number: "P-2026-000001",
  company_id: "c1",
  direction: "incoming",
  method: "cash",
  amount: "150.00",
  allocated: "0.00",
  unallocated: "150.00",
  paid_at: "2026-12-12T09:00:00Z",
  status: "pending",
  ...over,
});
const enrollment: EduEnrollment = {
  id: "e1",
  student: { id: "s1", full_name: "Асанова Айгуль" },
  group: { id: "g1", name: "ENG-1" },
  status: "active",
  start_date: "2026-12-02",
  end_date: null,
  price: "200.20",
  note: "",
};

function backend(invoices: Invoice[], payments: unknown[] = []) {
  server.use(
    http.get(api("/students/s1/balance/"), () =>
      HttpResponse.json({
        student_id: "s1",
        currency: "KGS",
        charged: "200.20",
        paid: "0.00",
        debt: "200.20",
        overdue_debt: "0.00",
        refunded: "0.00",
        invoices,
      }),
    ),
    http.get(api("/payments/"), () => HttpResponse.json(page(payments))),
    http.get(api("/fin-accounts/"), () =>
      HttpResponse.json(
        page([
          { id: "a1", company_id: "c1", branch_id: "b1", kind: "cash", name: "Касса 1", is_active: true },
        ]),
      ),
    ),
  );
}
const ALL: PermissionCode[] = [
  "education.student_payments.view",
  "finance.accounts.view",
  "finance.payments.view",
  "finance.payments.create",
  "finance.payments.update",
];

async function fillAndSubmit(amount: string) {
  await userEvent.click(await screen.findByRole("button", { name: "Принять оплату" }));
  await screen.findByRole("option", { hidden: true, name: "Касса 1" });
  await pickOption(screen.getByLabelText(/Касса или счёт/), "Касса 1");
  const field = screen.getByLabelText(/Сумма, KGS/);
  await userEvent.clear(field);
  await userEvent.type(field, amount);
  const buttons = screen.getAllByRole("button", { name: "Принять оплату" });
  await userEvent.click(buttons[buttons.length - 1]);
}

describe("allocateOldest", () => {
  it("гасит ранние счета первыми, без ошибок округления, только своей компании", () => {
    expect(allocateOldest("150.00", [second, invoice()], "c1")).toEqual([
      { invoice_id: "i1", amount: "100.10" },
      { invoice_id: "i2", amount: "49.90" },
    ]);
    expect(
      allocateOldest(
        "150.00",
        [invoice({ company_id: "c2" }), invoice({ status: "paid", balance_due: "0.00" })],
        "c1",
      ),
    ).toEqual([]);
  });
});

describe("StudentPayments", () => {
  it("с правом проведения: создаёт с Idempotency-Key, проводит и распределяет", async () => {
    backend([invoice(), second]);
    let key: string | null = null;
    let created: unknown;
    let posted: unknown;
    server.use(
      http.post(api("/payments/"), async ({ request }) => {
        key = request.headers.get("Idempotency-Key");
        created = await request.json();
        return HttpResponse.json(payment(), { status: 201 });
      }),
      http.post(api("/payments/pay1/post/"), async ({ request }) => {
        posted = await request.json();
        return HttpResponse.json(payment({ status: "posted" }));
      }),
    );
    renderApp(<StudentPayments studentId="s1" />, { me: me(...ALL, "finance.payments.approve") });
    await fillAndSubmit("150,00");
    await waitFor(() => expect(posted).toBeTruthy());
    expect(key).toBeTruthy();
    expect(created).toMatchObject({
      account_id: "a1",
      amount: "150.00",
      payer_id: "p1",
      direction: "incoming",
    });
    expect(posted).toEqual({
      allocations: [
        { invoice_id: "i1", amount: "100.10" },
        { invoice_id: "i2", amount: "49.90" },
      ],
    });
  });

  it("без права проведения платёж только регистрируется", async () => {
    backend([invoice()]);
    let creates = 0;
    let posts = 0;
    server.use(
      http.post(api("/payments/"), () => {
        creates += 1;
        return HttpResponse.json(payment(), { status: 201 });
      }),
      http.post(api("/payments/:id/post/"), () => {
        posts += 1;
        return HttpResponse.json(payment());
      }),
    );
    renderApp(<StudentPayments studentId="s1" />, { me: me(...ALL) });
    await fillAndSubmit("150");
    await waitFor(() => expect(creates).toBe(1));
    await waitFor(() => expect(screen.queryByLabelText(/Сумма, KGS/)).toBeNull());
    expect(posts).toBe(0);
  });

  it("неверная сумма не отправляется", async () => {
    backend([invoice()]);
    renderApp(<StudentPayments studentId="s1" />, { me: me(...ALL) });
    await fillAndSubmit("1.234");
    expect(await screen.findByText(/Введите сумму больше нуля/)).toBeInTheDocument();
  });

  it("кнопки проведения и приёма скрыты без прав", async () => {
    backend([invoice()], [payment()]);
    renderApp(<StudentPayments studentId="s1" enrollments={[enrollment]} />, {
      me: me("education.student_payments.view", "finance.payments.view"),
    });
    expect(await screen.findByText("Не проведён")).toBeInTheDocument();
    for (const name of ["Провести", "Отменить платёж", "Принять оплату", "График оплат: ENG-1"])
      expect(screen.queryByRole("button", { name })).toBeNull();
  });

  it("график оплат отправляет число частей и срок", async () => {
    backend([]);
    let body: unknown;
    server.use(
      http.post(api("/enrollments/e1/charge-schedule/"), async ({ request }) => {
        body = await request.json();
        return HttpResponse.json([invoice()], { status: 201 });
      }),
    );
    renderApp(<StudentPayments studentId="s1" enrollments={[enrollment]} />, {
      me: me("education.student_payments.view", "education.student_payments.create"),
    });
    await userEvent.click(await screen.findByRole("button", { name: "График оплат: ENG-1" }));
    await pickOption(screen.getByLabelText(/Число платежей/), "3");
    await userEvent.type(screen.getByLabelText(/Срок первого платежа/), "2026-12-25");
    await userEvent.click(screen.getByRole("button", { name: "Выставить счета" }));
    await waitFor(() => expect(body).toEqual({ installments: 3, first_due_on: "2026-12-25" }));
  });
});

describe("InvoicesPage", () => {
  it("показывает плательщика и ведёт на оплаты студента", async () => {
    server.use(http.get(api("/invoices/"), () => HttpResponse.json(page([invoice()]))));
    renderApp(<InvoicesPage />, { me: me("finance.invoices.view", "education.student_payments.view") });
    const links = await screen.findAllByRole("link", { name: "Асанова Айгуль" });
    expect(links[0]).toHaveAttribute("href", "/finance/students/s1");
  });
});
