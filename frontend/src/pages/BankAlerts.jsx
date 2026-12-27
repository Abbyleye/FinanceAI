import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import PaymentList from "../components/PaymentList";
import { money } from "../money";
import { useApiFetch } from "../useApiFetch";

const API_URL = (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

const buttonStyle =
  "rounded-xl bg-[#087F5B] px-5 py-3 font-semibold text-white shadow-sm transition hover:bg-[#066749] disabled:cursor-not-allowed disabled:opacity-60";

const secondaryStyle =
  "rounded-xl border border-emerald-900/15 bg-white px-5 py-3 font-semibold text-slate-700 transition hover:bg-emerald-50";

const notes = {
  possible_duplicate: "You may already have this expense",
  sent_twice: "This may be the same alert sent twice",
  unsure: "FinanceAI is not sure this is a payment",
};

const results = {
  added: "a payment, added for review",
  money_in: "money coming in, so it was not added",
  failed_payment: "a failed payment, so it was not added",
  not_a_payment: "not a payment, or FinanceAI could not read it",
  too_many_waiting: "not added, because too many alerts are waiting for review",
};

function CopyField({ label, value }) {
  const [copied, setCopied] = useState(false);

  async function copy() {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  }

  return (
    <div className="mt-4">
      <p className="text-sm font-semibold text-slate-700">{label}</p>
      <div className="mt-1 flex items-start gap-2">
        <code className="min-w-0 flex-1 whitespace-pre-wrap break-all rounded-lg bg-slate-100 p-3 text-xs text-slate-800">
          {value}
        </code>
        <button
          type="button"
          onClick={copy}
          aria-label={`Copy ${label}`}
          className="rounded-lg border border-emerald-900/15 bg-white px-3 py-2 text-sm font-semibold text-[#087F5B]"
        >
          {copied ? "Copied" : "Copy"}
        </button>
      </div>
    </div>
  );
}

function BankAlerts() {
  const apiFetch = useApiFetch();

  const [connection, setConnection] = useState(null);
  const [payments, setPayments] = useState([]);
  const [newKey, setNewKey] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [refreshing, setRefreshing] = useState(false);
  const [checkedAt, setCheckedAt] = useState(null);

  const selected = payments.filter((payment) => payment.selected);
  const total = selected.reduce((sum, payment) => sum + payment.amount, 0);
  const missingName = selected.some((payment) => !payment.name.trim());

  async function send(path, options) {
    const response = await apiFetch(`${API_URL}${path}`, options);

    if (!response.ok) {
      throw new Error("Something went wrong. Please try again.");
    }

    return response.json();
  }

  // Run one action at a time and show any problem on the page.
  async function run(action) {
    setError("");
    setMessage("");
    setBusy(true);

    try {
      await action();
    } catch (err) {
      setError(
        err.message === "Failed to fetch"
          ? "Cannot connect to FinanceAI. Please try again shortly."
          : err.message
      );
    } finally {
      setBusy(false);
    }
  }

  async function loadAlerts() {
    const { alerts, ...status } = await send("/alerts");

    setConnection(status);
    setCheckedAt(new Date());
    setPayments(
      alerts.map((alert) => ({
        ...alert,
        key: alert.id,
        group: alert.name,
        selected: alert.status === "new",
      }))
    );
  }

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    run(loadAlerts);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function refresh() {
    setRefreshing(true);
    await run(loadAlerts);
    setRefreshing(false);
  }

  const approve = () =>
    run(async () => {
      const { added } = await send("/alerts/approve", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          alerts: selected.map(({ id, name, amount, category, date }) => ({
            id,
            name,
            amount,
            category,
            date,
          })),
        }),
      });

      await loadAlerts();
      setMessage(`${added} ${added === 1 ? "expense" : "expenses"} added.`);
    });

  const dismiss = (payment) =>
    run(async () => {
      await send(`/alerts/${payment.id}`, { method: "DELETE" });
      setPayments((current) => current.filter((item) => item.id !== payment.id));
    });

  const connect = () =>
    run(async () => {
      const { key } = await send("/alerts/connection", { method: "POST" });
      setNewKey(key);
      await loadAlerts();
    });

  const disconnect = () =>
    run(async () => {
      await send("/alerts/connection", { method: "DELETE" });
      setNewKey("");
      await loadAlerts();
      setMessage("Your phone has been disconnected.");
    });

  return (
    <div className="mx-auto max-w-4xl">
      <Link to="/expenses" className="font-semibold text-[#087F5B] hover:underline">
        ← Back to Expenses
      </Link>

      <h2 className="mt-6 text-3xl font-extrabold text-slate-900">Automatic Alerts</h2>

      <p className="mt-2 text-slate-600">
        Your Android phone sends payment alerts from the bank apps you choose.
        Nothing is added to your expenses until you approve it.
      </p>

      {error && (
        <p role="alert" className="mt-6 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          {error}
        </p>
      )}

      {message && (
        <p role="status" className="mt-6 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800">
          {message}
        </p>
      )}

      {connection === null ? (
        !error && <p className="mt-8 text-slate-500">Loading your alerts...</p>
      ) : (
        <>
          <div className="mt-8 flex flex-wrap items-center justify-between gap-3">
            <h3 className="text-xl font-bold text-slate-900">To review ({payments.length})</h3>
            <button type="button" onClick={refresh} disabled={busy} className={`${secondaryStyle} disabled:cursor-wait disabled:opacity-60`}>
              {refreshing ? "Refreshing..." : "Refresh"}
            </button>
          </div>

          <p role="status" className="mt-2 text-xs text-slate-500">
            {refreshing
              ? "Checking for alerts. This can take a minute if FinanceAI was asleep."
              : checkedAt &&
                `Last checked at ${checkedAt.toLocaleTimeString("en-NG", { hour: "numeric", minute: "2-digit", second: "2-digit" })}`}
          </p>

          {payments.length === 0 ? (
            <p className="mt-3 rounded-xl border border-emerald-900/10 bg-white p-5 text-sm text-slate-500">
              No alerts are waiting.
            </p>
          ) : (
            <>
              <PaymentList
                payments={payments}
                setPayments={setPayments}
                notes={notes}
                onDismiss={dismiss}
              />

              {missingName && (
                <p className="mt-4 text-sm text-red-700">Every selected payment needs a name.</p>
              )}

              <button
                type="button"
                onClick={approve}
                disabled={busy || selected.length === 0 || missingName}
                className={`${buttonStyle} mt-6 w-full`}
              >
                {`Add ${selected.length} ${selected.length === 1 ? "expense" : "expenses"} (${money(total)})`}
              </button>
            </>
          )}

          <section className="mt-10 rounded-2xl border border-emerald-900/10 bg-white p-6 shadow-sm">
            <h3 className="text-xl font-bold text-slate-900">Your phone</h3>

            {connection.connected ? (
              <p className="mt-2 text-sm text-slate-600">
                {connection.last_received_at
                  ? `Last alert: ${new Date(connection.last_received_at).toLocaleString("en-NG", { dateStyle: "medium", timeStyle: "short" })}. It was ${results[connection.last_result] || "received"}.`
                  : "Waiting for the first alert from your phone."}
              </p>
            ) : (
              <p className="mt-2 text-sm text-slate-600">
                Not connected. A connection only lets your phone send alerts. It
                cannot see your account.
              </p>
            )}

            {newKey && (
              <div className="mt-5 rounded-xl border border-amber-200 bg-amber-50 p-4">
                <p className="text-sm text-amber-900">
                  Copy your key now, because it is shown only once. Keep it
                  private, like a password.
                </p>
                <CopyField label="Key" value={newKey} />
              </div>
            )}

            {connection.connected && (
              <details className="mt-5 rounded-xl border border-emerald-900/10 p-4" open={newKey !== ""}>
                <summary className="cursor-pointer text-sm font-semibold text-slate-700">
                  Details for the automation app on your phone
                </summary>
                <CopyField label="Address" value={`${API_URL}/alerts/incoming`} />
                <CopyField label="Header name" value="X-Alert-Key" />
                <CopyField label="Message" value={"{not_app_name}\n{not_title}\n{notification}"} />
              </details>
            )}

            <div className="mt-5 flex flex-wrap gap-3">
              <button type="button" onClick={connect} disabled={busy} className={connection.connected ? secondaryStyle : buttonStyle}>
                {connection.connected ? "Make a New Key" : "Connect My Phone"}
              </button>
              {connection.connected && (
                <button type="button" onClick={disconnect} disabled={busy} className={secondaryStyle}>
                  Disconnect
                </button>
              )}
            </div>

            {connection.connected && (
              <p className="mt-3 text-xs text-slate-500">
                Making a new key stops the old one from working.
              </p>
            )}
          </section>
        </>
      )}
    </div>
  );
}

export default BankAlerts;
