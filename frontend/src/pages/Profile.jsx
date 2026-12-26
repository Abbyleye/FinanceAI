import { useState } from "react";
import { Link } from "react-router-dom";

import { useApiFetch } from "../useApiFetch";

const API_URL = (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

const inputStyle =
  "w-full rounded-xl border border-emerald-900/15 bg-white px-4 py-3 text-slate-800 outline-none focus:border-[#087F5B] focus:ring-2 focus:ring-emerald-600/15";

const buttonStyle =
  "rounded-xl bg-[#087F5B] px-5 py-3 font-semibold text-white transition hover:bg-[#066749]";

function getLoggedInUser() {
  // Older versions kept a copy here that other people using the same
  // browser could see.
  localStorage.removeItem("financeai_profile");

  try {
    const user = JSON.parse(sessionStorage.getItem("financeai_user") || "{}");

    return { name: user.full_name || "", email: user.email || "" };
  } catch {
    return { name: "", email: "" };
  }
}

function Profile() {
  const apiFetch = useApiFetch();

  const [profile, setProfile] = useState(getLoggedInUser);
  const [name, setName] = useState(profile.name);
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  async function handleSave(event) {
    event.preventDefault();
    setError("");
    setSaving(true);

    try {
      const response = await apiFetch(`${API_URL}/me`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ full_name: name }),
      });

      if (!response.ok) throw new Error();

      const user = await response.json();
      sessionStorage.setItem("financeai_user", JSON.stringify(user));

      setProfile({ name: user.full_name, email: user.email });
      setEditing(false);
      setMessage("Your name has been saved.");
    } catch {
      setError("Your name was not saved. Please check it and try again.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#FAF9F4] px-4 py-8 text-slate-800 sm:px-8">
      <div className="mx-auto max-w-3xl">
        <Link
          to="/dashboard"
          className="font-semibold text-[#087F5B] hover:underline"
        >
          ← Back to Dashboard
        </Link>

        <header className="mt-8">
          <p className="text-sm font-semibold uppercase tracking-widest text-[#087F5B]">
            Your account
          </p>
          <h1 className="mt-2 text-3xl font-extrabold text-slate-900">
            My Profile
          </h1>
          <p className="mt-2 text-slate-600">
            View and manage your FinanceAI profile information.
          </p>
        </header>

        <section className="mt-8 rounded-2xl border border-emerald-900/10 bg-white p-6 shadow-sm sm:p-8">
          <div className="flex flex-wrap items-center gap-4 border-b border-slate-100 pb-6">
            <div className="flex h-16 w-16 items-center justify-center rounded-full bg-emerald-100 text-2xl font-bold text-[#087F5B]">
              {(profile.name || profile.email || "U")
                .charAt(0)
                .toUpperCase()}
            </div>

            <div>
              <h2 className="text-xl font-bold text-slate-900">
                {profile.name || "FinanceAI User"}
              </h2>
              <p className="text-sm text-slate-500">
                {profile.email || "No email available"}
              </p>
            </div>
          </div>

          {message && (
            <p
              role="status"
              className="mt-5 rounded-xl bg-emerald-50 p-3 text-sm text-[#087F5B]"
            >
              {message}
            </p>
          )}

          {editing ? (
            <form onSubmit={handleSave} className="mt-6 space-y-5">
              <div>
                <label
                  htmlFor="profile-name"
                  className="mb-2 block text-sm font-semibold"
                >
                  Full name
                </label>
                <input
                  id="profile-name"
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                  maxLength={100}
                  required
                  className={inputStyle}
                  placeholder="Enter your name"
                />
              </div>

              {error && (
                <p role="alert" className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
                  {error}
                </p>
              )}

              <div className="flex flex-wrap gap-3">
                <button type="submit" disabled={saving} className={`${buttonStyle} disabled:opacity-60`}>
                  {saving ? "Saving..." : "Save Changes"}
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setName(profile.name);
                    setEditing(false);
                    setMessage("");
                  }}
                  className="rounded-xl border border-slate-200 px-5 py-3 font-semibold hover:bg-slate-50"
                >
                  Cancel
                </button>
              </div>
            </form>
          ) : (
            <div className="mt-6">
              <div className="space-y-4">
                <div>
                  <p className="text-sm text-slate-500">Full name</p>
                  <p className="mt-1 font-semibold">
                    {profile.name || "Not provided"}
                  </p>
                </div>
                <div>
                  <p className="text-sm text-slate-500">Email address</p>
                  <p className="mt-1 break-words font-semibold">
                    {profile.email || "Not provided"}
                  </p>
                </div>
              </div>

              <button
                type="button"
                onClick={() => {
                  setName(profile.name);
                  setEditing(true);
                  setMessage("");
                }}
                className={`${buttonStyle} mt-6`}
              >
                Edit Profile
              </button>
            </div>
          )}
        </section>

        <section className="mt-6 rounded-2xl border border-emerald-900/10 bg-white p-6">
          <h2 className="font-bold text-slate-900">Account security</h2>
          <p className="mt-2 text-sm leading-6 text-slate-600">
            Use a password you do not use anywhere else, and never share it.
          </p>
          <Link
            to="/settings"
            className="mt-4 inline-block font-semibold text-[#087F5B] hover:underline"
          >
            Change your password →
          </Link>
        </section>
      </div>
    </div>
  );
}

export default Profile;