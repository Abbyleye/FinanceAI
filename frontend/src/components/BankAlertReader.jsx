import { useState } from "react";

const API_URL = (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

// Build the message shown after an alert has been read.
function describe(suggestion) {
  const notes = [];

  if (suggestion.type === "unknown") {
    notes.push("FinanceAI could not tell if this money went out or came in.");
  }
  if (suggestion.possible_duplicate) {
    notes.push("You already have an expense with this amount and date, so this may be a duplicate.");
  }
  if (!suggestion.name) notes.push("Please add a name.");
  if (!suggestion.category) notes.push("Please choose a category.");
  if (!suggestion.date) notes.push("No date was found, so today's date is used.");

  return notes;
}

function BankAlertReader({ apiFetch, onRead }) {
  const [text, setText] = useState("");
  const [reading, setReading] = useState(false);
  const [notes, setNotes] = useState(null);
  const [error, setError] = useState("");

  async function readAlert() {
    setError("");
    setNotes(null);
    setReading(true);

    try {
      const response = await apiFetch(`${API_URL}/expenses/read-alert`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "This alert is too long. Please paste one alert at a time."
        );
      }

      if (data.type === "credit") {
        throw new Error("This alert looks like money coming in, so it was not added as an expense.");
      }

      if (data.type === "failed") {
        throw new Error("This payment looks like it failed, so it was not added as an expense.");
      }

      onRead(data);
      setNotes(describe(data));
      setText("");
    } catch (err) {
      setError(
        err.message === "Failed to fetch"
          ? "Cannot connect to FinanceAI. Please try again shortly."
          : err.message
      );
    } finally {
      setReading(false);
    }
  }

  return (
    <div className="mt-5 rounded-xl border border-emerald-900/10 bg-white p-4">
      <label htmlFor="bank-alert" className="block text-sm font-medium text-slate-700">
        Paste one bank alert
      </label>

      <p className="mt-1 text-xs text-slate-500">
        Copy a debit SMS or email from any bank. FinanceAI does not save the alert text.
      </p>

      <textarea
        id="bank-alert"
        value={text}
        onChange={(event) => setText(event.target.value)}
        rows={5}
        maxLength={2000}
        className="mt-3 w-full rounded-xl border border-emerald-900/15 bg-white px-4 py-3 text-sm text-slate-800 outline-none focus:border-[#087F5B] focus:ring-2 focus:ring-emerald-600/15"
      />

      <button
        type="button"
        onClick={readAlert}
        disabled={reading || !text.trim()}
        className="mt-3 rounded-xl bg-[#087F5B] px-5 py-3 text-sm font-semibold text-white transition hover:bg-[#066749] disabled:cursor-not-allowed disabled:opacity-60"
      >
        {reading ? "Reading..." : "Read Alert"}
      </button>

      {error && (
        <p role="alert" className="mt-3 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
          {error}
        </p>
      )}

      {notes && (
        <div role="status" className="mt-3 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">
          <p className="font-semibold">Check the details below, then save.</p>
          {notes.map((note) => (
            <p key={note} className="mt-1">{note}</p>
          ))}
        </div>
      )}
    </div>
  );
}

export default BankAlertReader;
