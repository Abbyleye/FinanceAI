import { useState } from "react";
import { Link } from "react-router-dom";

import { expenseCategories } from "../categories";
import { useApiFetch } from "../useApiFetch";

const API_URL = (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

const fieldStyle =
  "w-full rounded-lg border border-emerald-900/15 bg-white px-3 py-2 text-sm text-slate-800 outline-none focus:border-[#087F5B] focus:ring-2 focus:ring-emerald-600/15";

const buttonStyle =
  "rounded-xl bg-[#087F5B] px-5 py-3 font-semibold text-white shadow-sm transition hover:bg-[#066749] disabled:cursor-not-allowed disabled:opacity-60";

const notes = {
  possible_duplicate: "You may already have this expense",
  refunded: "This looks refunded",
  own_account: "This may be your own account",
};

function money(value) {
  return `₦${Number(value).toLocaleString("en-NG", { maximumFractionDigits: 2 })}`;
}

function showDate(value) {
  return new Date(`${value}T00:00:00`).toLocaleDateString("en-NG", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

async function readResponse(response, fallback) {
  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new Error(typeof data.detail === "string" ? data.detail : fallback);
  }

  return data;
}

function StatementUpload() {
  const apiFetch = useApiFetch();

  const [statement, setStatement] = useState(null);
  const [payments, setPayments] = useState([]);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [added, setAdded] = useState(null);

  const selected = payments.filter((payment) => payment.selected);
  const total = selected.reduce((sum, payment) => sum + payment.amount, 0);
  const missingName = selected.some((payment) => !payment.name.trim());

  function showError(err) {
    setError(
      err.message === "Failed to fetch"
        ? "Cannot connect to FinanceAI. Please try again shortly."
        : err.message
    );
  }

  async function handleFile(event) {
    const file = event.target.files[0];
    event.target.value = "";

    if (!file) return;

    setError("");
    setAdded(null);
    setStatement(null);
    setPayments([]);

    if (file.size > 5 * 1024 * 1024) {
      setError("This file is larger than 5 MB. Try a shorter period.");
      return;
    }

    setBusy("reading");

    try {
      const response = await apiFetch(`${API_URL}/expenses/read-statement`, {
        method: "POST",
        headers: { "Content-Type": "application/octet-stream" },
        body: file,
      });

      const data = await readResponse(response, "FinanceAI could not read this file.");

      setStatement(data);
      setPayments(
        data.payments
          .filter((payment) => payment.status !== "already_added")
          .map((payment) => ({
            ...payment,
            // The original name links payments to the same person or shop.
            group: payment.name,
            selected: payment.status === "new",
          }))
      );
    } catch (err) {
      showError(err);
    } finally {
      setBusy("");
    }
  }

  function updatePayment(key, changes) {
    setPayments((current) =>
      current.map((payment) =>
        payment.source_key === key ? { ...payment, ...changes } : payment
      )
    );
  }

  // Choosing a category for one payment applies it to the same name.
  function updateCategory(group, category) {
    setPayments((current) =>
      current.map((payment) =>
        payment.group === group ? { ...payment, category } : payment
      )
    );
  }

  async function handleSave() {
    setError("");
    setBusy("saving");

    try {
      const response = await apiFetch(`${API_URL}/expenses/import`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          expenses: selected.map(({ name, amount, category, date, source_key }) => ({
            name,
            amount,
            category,
            date,
            source_key,
          })),
        }),
      });

      const data = await readResponse(response, "FinanceAI could not save these expenses.");

      setAdded(data.added);
      setStatement(null);
      setPayments([]);
    } catch (err) {
      showError(err);
    } finally {
      setBusy("");
    }
  }

  const alreadyAdded = statement
    ? statement.payments.length - payments.length
    : 0;

  return (
    <div className="mx-auto max-w-4xl">
      <Link to="/expenses" className="font-semibold text-[#087F5B] hover:underline">
        ← Back to Expenses
      </Link>

      <h2 className="mt-6 text-3xl font-extrabold text-slate-900">Upload Statement</h2>

      <p className="mt-2 text-slate-600">
        Add your spending from an Excel (.xlsx) bank statement. You check
        everything before it is saved, and FinanceAI does not keep the file.
      </p>

      <label
        className={`${buttonStyle} mt-6 inline-block cursor-pointer focus-within:ring-2 focus-within:ring-emerald-600/40 ${busy ? "pointer-events-none opacity-60" : ""}`}
      >
        {busy === "reading" ? "Reading..." : "Choose Excel File"}
        <input
          type="file"
          accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
          onChange={handleFile}
          disabled={busy !== ""}
          className="sr-only"
        />
      </label>

      {error && (
        <p role="alert" className="mt-6 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          {error}
        </p>
      )}

      {added !== null && (
        <p role="status" className="mt-6 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800">
          {added} {added === 1 ? "expense" : "expenses"} added.{" "}
          <Link to="/expenses" className="font-bold underline">
            View your expenses
          </Link>
        </p>
      )}

      {statement && (
        <>
          <div role="status" className="mt-6 space-y-1 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800">
            <p className="font-semibold">
              {payments.length} {payments.length === 1 ? "payment" : "payments"} to check.
            </p>
            {alreadyAdded > 0 && <p>{alreadyAdded} already added before, so not shown.</p>}
            {statement.own_transfers_skipped > 0 && (
              <p>
                {statement.own_transfers_skipped} moves between your own accounts
                were left out, so they are not counted twice.
              </p>
            )}
            {payments.some((payment) => !payment.selected) && (
              <p>Payments that are not ticked will not be added.</p>
            )}
            {payments.length > 0 && (
              <p>Changing a category also changes it for the same name.</p>
            )}
          </div>

          {!statement.totals_agree && (
            <p role="alert" className="mt-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
              The payments FinanceAI read do not add up to the total on your
              statement. Some may be missing, so please compare them carefully.
            </p>
          )}
        </>
      )}

      {payments.length > 0 && (
        <>
          <label className="mt-6 flex items-center gap-3 text-sm font-semibold text-slate-700">
            <input
              type="checkbox"
              checked={selected.length === payments.length}
              onChange={(event) =>
                setPayments((current) =>
                  current.map((payment) => ({ ...payment, selected: event.target.checked }))
                )
              }
              className="h-5 w-5 accent-[#087F5B]"
            />
            Select all
          </label>

          <ul className="mt-3 divide-y divide-emerald-900/10 rounded-2xl border border-emerald-900/10 bg-white shadow-sm">
            {payments.map((payment) => (
              <li
                key={payment.source_key}
                className={`grid grid-cols-[auto_1fr_auto] items-center gap-3 p-4 sm:grid-cols-[auto_1fr_10rem_7rem] ${payment.selected ? "" : "bg-slate-50"}`}
              >
                <input
                  type="checkbox"
                  aria-label={`Add ${payment.name}, ${money(payment.amount)}`}
                  checked={payment.selected}
                  onChange={(event) =>
                    updatePayment(payment.source_key, { selected: event.target.checked })
                  }
                  className="h-5 w-5 accent-[#087F5B]"
                />

                <div className="min-w-0">
                  <input
                    aria-label="Name"
                    value={payment.name}
                    maxLength={100}
                    onChange={(event) =>
                      updatePayment(payment.source_key, { name: event.target.value })
                    }
                    className={fieldStyle}
                  />
                  <p className="mt-1 text-xs text-slate-500">
                    {showDate(payment.date)}
                    {notes[payment.status] && (
                      <span className="font-semibold text-amber-700">
                        {" "}· {notes[payment.status]}
                      </span>
                    )}
                  </p>
                </div>

                <p className="text-right text-sm font-bold text-slate-900 sm:order-last">
                  {money(payment.amount)}
                </p>

                <select
                  aria-label="Category"
                  value={payment.category}
                  onChange={(event) => updateCategory(payment.group, event.target.value)}
                  className={`${fieldStyle} col-span-2 col-start-2 sm:col-span-1 sm:col-start-auto`}
                >
                  {!expenseCategories.includes(payment.category) && (
                    <option value={payment.category}>{payment.category}</option>
                  )}
                  {expenseCategories.map((category) => (
                    <option key={category} value={category}>
                      {category}
                    </option>
                  ))}
                </select>
              </li>
            ))}
          </ul>

          {missingName && (
            <p className="mt-4 text-sm text-red-700">Every selected payment needs a name.</p>
          )}

          <button
            type="button"
            onClick={handleSave}
            disabled={busy !== "" || selected.length === 0 || missingName}
            className={`${buttonStyle} mt-6 w-full`}
          >
            {busy === "saving"
              ? "Saving..."
              : `Add ${selected.length} ${selected.length === 1 ? "expense" : "expenses"} (${money(total)})`}
          </button>
        </>
      )}
    </div>
  );
}

export default StatementUpload;
