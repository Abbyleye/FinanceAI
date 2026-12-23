import { useState } from "react";
import { Link, useLocation } from "react-router-dom";

const API_URL = (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

const inputStyle =
  "w-full rounded-xl border border-emerald-900/15 bg-white px-4 py-3 text-slate-800 outline-none placeholder:text-slate-400 transition focus:border-[#087F5B] focus:ring-2 focus:ring-emerald-600/15";

function ResetPassword() {
  const location = useLocation();

  // The link looks like /reset-password#token=...
  const token = new URLSearchParams(location.hash.slice(1)).get("token");

  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPasswords, setShowPasswords] = useState(false);
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");

    if (password.length < 8) {
      setError("Your password must contain at least 8 characters.");
      return;
    }

    if (password !== confirmPassword) {
      setError("Your passwords do not match.");
      return;
    }

    setLoading(true);

    try {
      const response = await fetch(`${API_URL}/auth/reset-password`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ token, new_password: password }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "Password reset failed. Please check your details."
        );
      }

      setMessage(data.message);
      setPassword("");
      setConfirmPassword("");
    } catch (err) {
      setError(
        err.message === "Failed to fetch"
          ? "Cannot connect to FinanceAI. Please try again shortly."
          : err.message
      );
    } finally {
      setLoading(false);
    }
  }

  let content;

  if (message) {
    content = (
      <>
        <p
          role="status"
          className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm leading-5 text-emerald-800"
        >
          {message}
        </p>

        <Link
          to="/login"
          className="mt-6 block w-full rounded-xl bg-[#087F5B] py-3.5 text-center font-bold text-white shadow-lg shadow-emerald-900/15 transition hover:bg-[#066749]"
        >
          Go to Log In
        </Link>
      </>
    );
  } else if (!token) {
    content = (
      <p
        role="alert"
        className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm leading-5 text-red-700"
      >
        This reset link is incomplete. Please request a new one.
      </p>
    );
  } else {
    content = (
      <form onSubmit={handleSubmit} className="space-y-5">
        <div>
          <label
            htmlFor="reset-password"
            className="mb-2 block text-sm font-semibold text-slate-700"
          >
            New Password
          </label>

          <input
            id="reset-password"
            type={showPasswords ? "text" : "password"}
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            placeholder="Create a new password"
            autoComplete="new-password"
            minLength={8}
            maxLength={128}
            required
            className={inputStyle}
          />

          <p className="mt-2 text-xs text-slate-500">
            Use at least 8 characters.
          </p>
        </div>

        <div>
          <label
            htmlFor="reset-confirm-password"
            className="mb-2 block text-sm font-semibold text-slate-700"
          >
            Confirm New Password
          </label>

          <input
            id="reset-confirm-password"
            type={showPasswords ? "text" : "password"}
            value={confirmPassword}
            onChange={(event) => setConfirmPassword(event.target.value)}
            placeholder="Enter your new password again"
            autoComplete="new-password"
            minLength={8}
            maxLength={128}
            required
            className={inputStyle}
          />
        </div>

        <label className="flex items-center gap-2 text-sm text-slate-600">
          <input
            type="checkbox"
            checked={showPasswords}
            onChange={(event) => setShowPasswords(event.target.checked)}
            className="h-4 w-4 accent-[#087F5B]"
          />
          Show passwords
        </label>

        {error && (
          <p
            role="alert"
            className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm leading-5 text-red-700"
          >
            {error}
          </p>
        )}

        <button
          type="submit"
          disabled={loading}
          className="w-full rounded-xl bg-[#087F5B] py-3.5 font-bold text-white shadow-lg shadow-emerald-900/15 transition hover:bg-[#066749] disabled:cursor-not-allowed disabled:opacity-60"
        >
          {loading ? "Saving..." : "Set New Password"}
        </button>
      </form>
    );
  }

  return (
    <main className="relative flex min-h-screen items-center justify-center overflow-hidden bg-[#FAF9F4] px-4 py-10 text-slate-800">
      <div
        className="pointer-events-none absolute inset-0 overflow-hidden"
        aria-hidden="true"
      >
        <div className="absolute -left-32 top-10 h-80 w-80 rounded-full bg-emerald-200/40 blur-[100px]" />
        <div className="absolute -right-20 bottom-0 h-96 w-96 rounded-full bg-amber-100/60 blur-[110px]" />
      </div>

      <div className="relative z-10 w-full max-w-md">
        <Link
          to="/"
          className="mb-8 block text-center text-3xl font-extrabold tracking-tight text-slate-900"
        >
          Finance<span className="text-[#087F5B]">AI</span>
        </Link>

        <div className="rounded-3xl border border-emerald-900/10 bg-white/95 p-6 shadow-xl shadow-emerald-950/5 backdrop-blur-sm sm:p-8">
          <div className="mb-8 text-center">
            <h1 className="text-3xl font-extrabold tracking-tight text-slate-900">
              Choose a New Password
            </h1>
          </div>

          {content}

          {!message && (
            <p className="mt-6 text-center text-sm text-slate-600">
              Link not working?{" "}
              <Link
                to="/forgot-password"
                className="font-bold text-[#087F5B] transition hover:text-[#066749]"
              >
                Request a new one
              </Link>
            </p>
          )}
        </div>

        <p className="mt-6 text-center text-xs text-slate-500">
          FinanceAI · Thoughtful money management.
        </p>
      </div>
    </main>
  );
}

export default ResetPassword;
