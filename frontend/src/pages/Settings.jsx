import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { loadFinances, saveFinances } from "../finances";
import { useApiFetch } from "../useApiFetch";

const API_URL = (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

const inputStyle =
  "w-full rounded-xl border border-emerald-900/15 bg-white px-4 py-3 text-slate-800 outline-none focus:border-[#087F5B] focus:ring-2 focus:ring-emerald-600/15";

const buttonStyle =
  "w-full rounded-xl bg-[#087F5B] px-5 py-3 font-semibold text-white transition hover:bg-[#066749] disabled:cursor-not-allowed disabled:opacity-60";

const cardStyle =
  "rounded-2xl border border-emerald-900/10 bg-white p-6 shadow-sm sm:p-8";

const labelStyle = "mb-2 mt-5 block text-sm font-semibold";

function Notice({ notice }) {
  if (!notice) return null;

  return notice.error ? (
    <p role="alert" className="mt-5 rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
      {notice.text}
    </p>
  ) : (
    <p role="status" className="mt-5 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">
      {notice.text}
    </p>
  );
}

function BudgetSettings() {
  const apiFetch = useApiFetch();

  const [budget, setBudget] = useState("");
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState(null);

  useEffect(() => {
    loadFinances(apiFetch)
      .then((finances) => {
        if (finances.budget !== null) setBudget(String(finances.budget));
      })
      .catch((err) => setNotice({ error: true, text: err.message }));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function handleSave(event) {
    event.preventDefault();
    setNotice(null);
    setSaving(true);

    try {
      await saveFinances(apiFetch, { monthly_budget: Number(budget) });
      setNotice({ text: "Your monthly budget has been saved." });
    } catch (err) {
      setNotice({ error: true, text: err.message });
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className={cardStyle}>
      <h2 className="text-xl font-bold text-slate-900">Monthly budget</h2>

      <form onSubmit={handleSave}>
        <label htmlFor="settings-budget" className={labelStyle}>
          Most you want to spend each month (₦)
        </label>

        <input
          id="settings-budget"
          type="number"
          min="0"
          step="any"
          value={budget}
          onChange={(event) => setBudget(event.target.value)}
          placeholder="Not set yet"
          required
          className={inputStyle}
        />

        <Notice notice={notice} />

        <button type="submit" disabled={saving} className={`${buttonStyle} mt-5`}>
          {saving ? "Saving..." : "Save Budget"}
        </button>
      </form>
    </section>
  );
}

function PasswordSettings() {
  const apiFetch = useApiFetch();

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPasswords, setShowPasswords] = useState(false);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState(null);

  async function handleSave(event) {
    event.preventDefault();
    setNotice(null);

    if (newPassword !== confirmPassword) {
      setNotice({ error: true, text: "Your new passwords do not match." });
      return;
    }

    setSaving(true);

    try {
      const response = await apiFetch(`${API_URL}/me/password`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword,
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "Your new password must have 8 to 128 characters."
        );
      }

      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      setNotice({ text: data.message });
    } catch (err) {
      setNotice({
        error: true,
        text:
          err.message === "Failed to fetch"
            ? "Cannot connect to FinanceAI. Please try again shortly."
            : err.message,
      });
    } finally {
      setSaving(false);
    }
  }

  const type = showPasswords ? "text" : "password";

  return (
    <section className={cardStyle}>
      <h2 className="text-xl font-bold text-slate-900">Change password</h2>

      <form onSubmit={handleSave}>
        <label htmlFor="current-password" className={labelStyle}>
          Current password
        </label>
        <input
          id="current-password"
          type={type}
          value={currentPassword}
          onChange={(event) => setCurrentPassword(event.target.value)}
          autoComplete="current-password"
          maxLength={128}
          required
          className={inputStyle}
        />

        <label htmlFor="new-password" className={labelStyle}>
          New password
        </label>
        <input
          id="new-password"
          type={type}
          value={newPassword}
          onChange={(event) => setNewPassword(event.target.value)}
          autoComplete="new-password"
          minLength={8}
          maxLength={128}
          required
          className={inputStyle}
        />
        <p className="mt-2 text-xs text-slate-500">Use at least 8 characters.</p>

        <label htmlFor="confirm-password" className={labelStyle}>
          Confirm new password
        </label>
        <input
          id="confirm-password"
          type={type}
          value={confirmPassword}
          onChange={(event) => setConfirmPassword(event.target.value)}
          autoComplete="new-password"
          minLength={8}
          maxLength={128}
          required
          className={inputStyle}
        />

        <label className="mt-4 flex items-center gap-2 text-sm text-slate-600">
          <input
            type="checkbox"
            checked={showPasswords}
            onChange={(event) => setShowPasswords(event.target.checked)}
            className="h-4 w-4 accent-[#087F5B]"
          />
          Show passwords
        </label>

        <Notice notice={notice} />

        <button type="submit" disabled={saving} className={`${buttonStyle} mt-5`}>
          {saving ? "Saving..." : "Change Password"}
        </button>
      </form>
    </section>
  );
}

function Settings() {
  return (
    <div className="min-h-screen bg-[#FAF9F4] px-4 py-8 text-slate-800 sm:px-8">
      <div className="mx-auto max-w-3xl">
        <Link to="/dashboard" className="font-semibold text-[#087F5B] hover:underline">
          ← Back to Dashboard
        </Link>

        <h1 className="mt-8 text-3xl font-extrabold text-slate-900">Settings</h1>
        <p className="mt-2 text-slate-600">Manage your budget and password.</p>

        <div className="mt-8 space-y-6">
          <BudgetSettings />
          <PasswordSettings />
        </div>
      </div>
    </div>
  );
}

export default Settings;
