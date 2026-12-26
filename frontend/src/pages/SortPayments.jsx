import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { expenseCategories } from "../categories";
import { useApiFetch } from "../useApiFetch";

const API_URL = (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

function money(value) {
  return `₦${Number(value).toLocaleString("en-NG", { maximumFractionDigits: 2 })}`;
}

// Put all payments with the same name together, biggest total first.
function groupByName(expenses) {
  const groups = new Map();

  for (const expense of expenses) {
    const key = expense.name.trim().toLowerCase();
    const group = groups.get(key) || {
      key,
      name: expense.name,
      count: 0,
      total: 0,
      categories: new Set(),
    };

    group.count += 1;
    group.total += expense.amount;
    group.categories.add(expense.category);
    groups.set(key, group);
  }

  return [...groups.values()]
    .map(({ categories, ...group }) => ({
      ...group,
      // Empty when the payments have different categories.
      category: categories.size === 1 ? [...categories][0] : "",
      wasUnsorted: categories.has("Others"),
      status: "",
    }))
    .sort((a, b) => b.total - a.total);
}

function SortPayments() {
  const apiFetch = useApiFetch();

  const [groups, setGroups] = useState([]);
  const [showAll, setShowAll] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    apiFetch(`${API_URL}/expenses`)
      .then((response) => {
        if (!response.ok) throw new Error();
        return response.json();
      })
      .then((expenses) => setGroups(groupByName(expenses)))
      .catch(() => setError("FinanceAI could not load your payments. Please reload the page."))
      .finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function updateGroup(key, changes) {
    setGroups((current) =>
      current.map((group) => (group.key === key ? { ...group, ...changes } : group))
    );
  }

  async function changeCategory(group, category) {
    setError("");
    updateGroup(group.key, { category, status: "saving" });

    try {
      const response = await apiFetch(`${API_URL}/expenses/category`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: group.name, category }),
      });

      if (!response.ok) throw new Error();

      updateGroup(group.key, { status: "saved" });
    } catch {
      updateGroup(group.key, { category: group.category, status: "" });
      setError(`The category for ${group.name} was not saved. Please try again.`);
    }
  }

  // Sorted names stay on screen so a wrong choice is easy to correct.
  const visible = showAll ? groups : groups.filter((group) => group.wasUnsorted);
  const left = groups.filter(
    (group) => group.wasUnsorted && group.status !== "saved"
  ).length;

  return (
    <div className="mx-auto max-w-3xl">
      <Link to="/expenses" className="font-semibold text-[#087F5B] hover:underline">
        ← Back to Expenses
      </Link>

      <h2 className="mt-6 text-3xl font-extrabold text-slate-900">Sort Payments</h2>

      <p className="mt-2 text-slate-600">
        Choose a category once and it applies to every payment with that name.
        FinanceAI remembers it for your next statement.
      </p>

      <p className="mt-3 text-sm text-slate-600">
        Choose <strong>Not spending</strong> for money you moved to your own account.
      </p>

      {error && (
        <p role="alert" className="mt-6 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          {error}
        </p>
      )}

      {loading ? (
        <p className="mt-8 text-slate-500">Loading your payments...</p>
      ) : (
        <>
          <div className="mt-6 flex flex-wrap items-center justify-between gap-3">
            <p role="status" className="font-semibold text-slate-800">
              {left === 0
                ? "Everything has been sorted."
                : `${left} ${left === 1 ? "name" : "names"} left to sort`}
            </p>

            <label className="flex items-center gap-2 text-sm text-slate-600">
              <input
                type="checkbox"
                checked={showAll}
                onChange={(event) => setShowAll(event.target.checked)}
                className="h-5 w-5 accent-[#087F5B]"
              />
              Show all names
            </label>
          </div>

          {visible.length > 0 && (
            <ul className="mt-4 divide-y divide-emerald-900/10 rounded-2xl border border-emerald-900/10 bg-white shadow-sm">
              {visible.map((group) => (
                <li
                  key={group.key}
                  className="grid gap-3 p-4 sm:grid-cols-[1fr_13rem] sm:items-center"
                >
                  <div className="min-w-0">
                    <p className="break-words font-semibold text-slate-900">{group.name}</p>
                    <p className="mt-1 text-sm text-slate-500">
                      {money(group.total)} · {group.count}{" "}
                      {group.count === 1 ? "payment" : "payments"}
                      {group.status === "saved" && (
                        <span className="font-semibold text-[#087F5B]"> · Saved ✓</span>
                      )}
                      {group.status === "saving" && <span> · Saving...</span>}
                    </p>
                  </div>

                  <select
                    aria-label={`Category for ${group.name}`}
                    value={group.category}
                    disabled={group.status === "saving"}
                    onChange={(event) => changeCategory(group, event.target.value)}
                    className="w-full rounded-lg border border-emerald-900/15 bg-white px-3 py-2 text-sm text-slate-800 outline-none focus:border-[#087F5B] focus:ring-2 focus:ring-emerald-600/15"
                  >
                    {group.category === "" && (
                      <option value="" disabled>
                        Different categories
                      </option>
                    )}
                    {group.category !== "" && !expenseCategories.includes(group.category) && (
                      <option value={group.category}>{group.category}</option>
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
          )}
        </>
      )}
    </div>
  );
}

export default SortPayments;
