import { useEffect, useRef, useState } from "react";

import { useNavigate } from "react-router-dom";

import ReactMarkdown from "react-markdown";

import BankAlertReader from "../components/BankAlertReader";
import { SAVINGS, countsAsSpending, expenseCategories } from "../categories";
import { loadFinances, saveFinances } from "../finances";

import {

  PieChart,

  Pie,

  Cell,

  Tooltip,

  Legend,

  ResponsiveContainer,

} from "recharts";

const API_URL = (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");


const chartColors = [

  "#087F5B", "#0EA5A4", "#65A30D", "#D97706", "#DB2777",

  "#7C3AED", "#64748B", "#2563EB", "#9333EA", "#DC2626",

  "#0891B2", "#CA8A04", "#4F46E5",

  "#BE185D", "#0F766E", "#B45309", "#475569", "#15803D", "#94A3B8",

];

const cardStyle =

  "rounded-2xl border border-emerald-900/10 bg-white/90 p-6 shadow-sm shadow-emerald-950/5";

const inputStyle =

  "w-full rounded-xl border border-emerald-900/15 bg-white px-4 py-3 text-slate-800 outline-none placeholder:text-slate-400 focus:border-[#087F5B] focus:ring-2 focus:ring-emerald-600/15";

const numberInputStyle =

  `${inputStyle} [appearance:textfield] [&::-webkit-inner-spin-button]:appearance-none [&::-webkit-outer-spin-button]:appearance-none`;

const buttonStyle =

  "rounded-xl bg-[#087F5B] px-5 py-3 font-semibold text-white shadow-sm transition hover:bg-[#066749] disabled:cursor-not-allowed disabled:opacity-60";

const secondaryButtonStyle =

  "rounded-xl border border-emerald-900/15 bg-white px-5 py-3 font-semibold text-slate-700 transition hover:bg-emerald-50 disabled:cursor-not-allowed disabled:opacity-60";


function getToday() {

  const today = new Date();

  const year = today.getFullYear();

  const month = String(today.getMonth() + 1).padStart(2, "0");

  const day = String(today.getDate()).padStart(2, "0");

  return `${year}-${month}-${day}`;

}

function Dashboard({ view = "dashboard" }) {

  const navigate = useNavigate();

  const [expenses, setExpenses] = useState([]);

  const [loading, setLoading] = useState(true);

  const [error, setError] = useState("");

  const [saving, setSaving] = useState(false);

  const [deleting, setDeleting] = useState(false);

  const [aiInsights, setAiInsights] = useState("");

  const [aiLoading, setAiLoading] = useState(false);

  const [aiError, setAiError] = useState("");

  // Prevent an older AI response from replacing insights for a newer budget.

  const aiRequestId = useRef(0);

  // "loading", "ready" or "failed". Figures are shown only when ready.
  const [financesStatus, setFinancesStatus] = useState("loading");

  // These stay null until the user sets them.
  const [balance, setBalance] = useState(null);

  const [editingBalance, setEditingBalance] = useState(false);

  const [monthlyBudget, setMonthlyBudget] = useState(null);

  const [budgetInput, setBudgetInput] = useState("");

  const [showBudgetForm, setShowBudgetForm] = useState(false);

  const [showExpenseForm, setShowExpenseForm] = useState(false);

  const [showAlertReader, setShowAlertReader] = useState(false);

  const [alertCount, setAlertCount] = useState(0);

  const [expenseToDelete, setExpenseToDelete] = useState(null);

  const [expenseName, setExpenseName] = useState("");

  const [amount, setAmount] = useState("");

  const [category, setCategory] = useState("");

  const [date, setDate] = useState(getToday());

  const [editingExpenseId, setEditingExpenseId] = useState(null);

  const [searchTerm, setSearchTerm] = useState("");

  const [filterCategory, setFilterCategory] = useState("");

  // Attach the user's access token to protected API requests.

  async function apiFetch(url, options = {}) {

    const token = sessionStorage.getItem("financeai_access_token");

    const headers = new Headers(options.headers || {});

    if (token) {

      headers.set("Authorization", `Bearer ${token}`);

    }

    const response = await fetch(url, {

      ...options,

      headers,

    });

    if (response.status === 401) {

      sessionStorage.removeItem("financeai_access_token");

      sessionStorage.removeItem("financeai_user");

      navigate("/login", { replace: true });

      throw new Error("Your login session has expired. Please log in again.");

    }

    return response;

  }

  async function loadExpenses() {

    try {

      setError("");

      const response = await apiFetch(`${API_URL}/expenses`);

      if (!response.ok) {

        throw new Error("FinanceAI could not load your expenses. Please try again.");

      }

      const data = await response.json();

      if (!Array.isArray(data)) {

        throw new Error("The server returned an unexpected expenses response.");

      }

      setExpenses(data);

    } catch (err) {

      setError(

        err.message ||

          "Unable to connect to FinanceAI. Check that your backend is running."

      );

    } finally {

      setLoading(false);

    }

  }

  function showFinances(finances) {
    setMonthlyBudget(finances.budget);
    setBalance(finances.balance);
    setFinancesStatus("ready");
  }

  async function loadAlertCount() {
    try {
      const response = await apiFetch(`${API_URL}/alerts`);

      if (response.ok) {
        setAlertCount((await response.json()).alerts.length);
      }
    } catch {
      // The page still works without this count.
    }
  }

  async function loadSavedFinances() {
    try {
      showFinances(await loadFinances(apiFetch));
    } catch (err) {
      setFinancesStatus("failed");
      setError(err.message);
    }
  }

  async function loadAIInsights(budgetToUse = monthlyBudget) {

    const requestId = ++aiRequestId.current;

    try {

      setAiLoading(true);

      setAiError("");

      const response = await apiFetch(

        budgetToUse === null
          ? `${API_URL}/ai/insights`
          : `${API_URL}/ai/insights?budget=${encodeURIComponent(budgetToUse)}`

      );

      if (!response.ok) {

        throw new Error(

          "Unable to load AI insights. Please try again."

        );

      }

      const data = await response.json();

      // Ignore results from requests made with an older budget.

      if (requestId === aiRequestId.current) {

        setAiInsights(

          data.insights || "Add some expenses to receive personalized insights."

        );

      }

    } catch (err) {

      if (requestId === aiRequestId.current) {

        setAiError(

          err.message || "AI insights are temporarily unavailable."

        );

      }

    } finally {

      if (requestId === aiRequestId.current) {

        setAiLoading(false);

      }

    }

  }

  useEffect(() => {

    // Older versions kept these in the browser, where another person
    // using the same browser could see them.
    localStorage.removeItem("financeai_budget");
    localStorage.removeItem("financeai_balance");

    loadExpenses();
    loadSavedFinances();
    loadAlertCount();

    // eslint-disable-next-line react-hooks/exhaustive-deps

  }, []);

  useEffect(() => {

    if (financesStatus === "ready") {
      loadAIInsights(monthlyBudget);
    }

    // eslint-disable-next-line react-hooks/exhaustive-deps

  }, [monthlyBudget, financesStatus]);

  const now = new Date();

  const money = (value) =>

    `₦${Number(value || 0).toLocaleString("en-NG", {

      minimumFractionDigits: 0,

      maximumFractionDigits: 2,

    })}`;

  const spending = expenses.filter(countsAsSpending);

  const isThisMonth = (expense) => {
    const expenseDate = new Date(`${expense.date}T12:00:00`);

    return (
      expenseDate.getMonth() === now.getMonth() &&
      expenseDate.getFullYear() === now.getFullYear()
    );
  };

  const addAmounts = (list) =>
    list.reduce((total, expense) => total + Number(expense.amount || 0), 0);

  const totalExpenses = addAmounts(spending);
  const monthlySpending = addAmounts(spending.filter(isThisMonth));
  const savedThisMonth = addAmounts(
    expenses.filter((expense) => expense.category === SAVINGS && isThisMonth(expense))
  );

  const unsortedCount = expenses.filter(
    (expense) => (expense.category || "Others") === "Others"
  ).length;

  const budgetIsSet = monthlyBudget !== null;

  const budgetRemaining = budgetIsSet ? monthlyBudget - monthlySpending : 0;

  const financesMoney = (value) => {
    if (financesStatus === "loading") return "Loading...";
    if (financesStatus === "failed") return "Unavailable";
    if (value === null) return "Not set yet";
    return money(value);
  };

  const categorySpending = spending.reduce((result, expense) => {

    const expenseCategory = expense.category || "Others";

    result[expenseCategory] =

      (result[expenseCategory] || 0) + Number(expense.amount || 0);

    return result;

  }, {});

  // Biggest category first.
  const categoryChartData = Object.entries(categorySpending)
    .map(([name, value]) => ({ name, value }))
    .sort((a, b) => b.value - a.value);

  const filteredExpenses = expenses.filter((expense) => {

    const name = String(expense.name || "");

    const matchesSearch = name.toLowerCase().includes(searchTerm.toLowerCase());

    const matchesCategory =

      filterCategory === "" ||

      (expense.category || "Others") === filterCategory;

    return matchesSearch && matchesCategory;

  });

  const resetExpenseForm = () => {

    setExpenseName("");

    setAmount("");

    setCategory("");

    setDate(getToday());

    setEditingExpenseId(null);

    setShowExpenseForm(false);

    setShowAlertReader(false);

  };

  // Fill the expense form from a bank alert. The user still checks and saves it.
  const fillFromAlert = (suggestion) => {
    setExpenseName(suggestion.name || "");
    setAmount(String(suggestion.amount));
    setCategory(suggestion.category || "");
    setDate(suggestion.date || getToday());
  };

  const handleBalanceSubmit = async (event) => {

    event.preventDefault();

    const value = event.currentTarget.elements.balanceAmount.value;

    if (

      value.trim() === "" ||

      !Number.isFinite(Number(value)) ||

      Number(value) < 0

    ) {

      setError("Please enter a valid available balance.");

      return;

    }

    const newBalance = Number(value);

    try {
      showFinances(await saveFinances(apiFetch, { available_balance: newBalance }));
      setEditingBalance(false);
      setError("");
    } catch (err) {
      setError(err.message);
    }

  };

  const handleBudgetSubmit = async (event) => {

    event.preventDefault();

    if (

      budgetInput.trim() === "" ||

      !Number.isFinite(Number(budgetInput)) ||

      Number(budgetInput) < 0

    ) {

      setError("Please enter a valid monthly budget.");

      return;

    }

    try {
      showFinances(await saveFinances(apiFetch, { monthly_budget: Number(budgetInput) }));
      setBudgetInput("");
      setShowBudgetForm(false);
      setError("");
    } catch (err) {
      setError(err.message);
    }

  };

  const handleSubmit = async (event) => {

    event.preventDefault();

    setError("");

    if (!expenseName.trim() || amount.trim() === "" || !category || !date) {

      setError("Please complete all expense fields.");

      return;

    }

    const numericAmount = Number(amount);

    if (!Number.isFinite(numericAmount) || numericAmount <= 0) {

      setError("The amount must be greater than zero.");

      return;

    }

    const expenseData = {

      name: expenseName.trim(),

      amount: numericAmount,

      category,

      date,

    };

    setSaving(true);

    try {

      const isEditing = editingExpenseId !== null;

      const url = isEditing

        ? `${API_URL}/expenses/${editingExpenseId}`

        : `${API_URL}/expenses`;

      const response = await apiFetch(url, {

        method: isEditing ? "PUT" : "POST",

        headers: { "Content-Type": "application/json" },

        body: JSON.stringify(expenseData),

      });

      if (!response.ok) {

        let message = "FinanceAI could not save the expense.";

        try {

          const details = await response.json();

          if (typeof details.detail === "string") {

            message = details.detail;

          } else if (Array.isArray(details.detail)) {

            message = details.detail.map((item) => item.msg).join(" ");

          }

        } catch {

          // Keep the default error message.

        }

        throw new Error(message);

      }

      resetExpenseForm();

      await loadExpenses();

      await loadAIInsights();

    } catch (err) {

      setError(err.message || "Unable to save your expense. Please try again.");

    } finally {

      setSaving(false);

    }

  };

  const handleDeleteExpense = async () => {

    if (!expenseToDelete || deleting) return;

    setDeleting(true);

    setError("");

    try {

      const response = await apiFetch(

        `${API_URL}/expenses/${expenseToDelete.id}`,

        { method: "DELETE" }

      );

      if (!response.ok) {

        let message = "FinanceAI could not delete the expense.";

        try {

          const details = await response.json();

          if (typeof details.detail === "string") {

            message = details.detail;

          }

        } catch {

          // Keep the default error message.

        }

        throw new Error(message);

      }

      if (editingExpenseId === expenseToDelete.id) {

        resetExpenseForm();

      }

      setExpenseToDelete(null);

      await loadExpenses();

      await loadAIInsights();

    } catch (err) {

      setError(err.message || "Unable to delete your expense. Please try again.");

    } finally {

      setDeleting(false);

    }

  };

  const handleEditExpense = (expense) => {

    setExpenseName(expense.name || "");

    setAmount(String(expense.amount ?? ""));

    setCategory(expense.category || "Others");

    setDate(expense.date || getToday());

    setEditingExpenseId(expense.id);

    setShowExpenseForm(true);

    setError("");

    document.getElementById("transactions")?.scrollIntoView({

      behavior: "smooth",

      block: "start",

    });

  };

  const openExpenseForm = () => {

    resetExpenseForm();

    setError("");

    setShowExpenseForm(true);

    window.setTimeout(() => {

      document.getElementById("expense-form")?.scrollIntoView({

        behavior: "smooth",

        block: "center",

      });

    }, 50);

  };

  const budgetUsed =

    monthlyBudget > 0

      ? (monthlySpending / monthlyBudget) * 100

      : monthlySpending > 0

        ? 100

        : 0;

  const getCategoryColor = (categoryName) => {

    const index = expenseCategories.indexOf(categoryName);

    return chartColors[index >= 0 ? index % chartColors.length : 0];

  };

  const preventWheelChange = (event) => event.currentTarget.blur();

  const openDatePicker = (event) => {

    try {

      event.currentTarget.showPicker?.();

    } catch {

      // The browser may not allow opening the picker programmatically.

    }

  };

  return (
    <>
      <div className="pointer-events-none fixed inset-0 overflow-hidden">
        <div className="absolute -right-24 -top-24 h-80 w-80 rounded-full bg-emerald-100/60 blur-3xl" />
        <div className="absolute -bottom-32 left-1/3 h-80 w-80 rounded-full bg-amber-100/40 blur-3xl" />
      </div>

      <div className="relative min-w-0">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="text-sm font-semibold uppercase tracking-[0.2em] text-[#087F5B]">
              {view === "dashboard" ? "Your financial overview" : `Manage your ${view}`}
            </p>
            <h2 className="mt-2 text-3xl font-extrabold tracking-tight text-slate-900 sm:text-4xl">
              {view === "dashboard" ? "Dashboard" : view.charAt(0).toUpperCase() + view.slice(1)}<span className="text-[#087F5B]">.</span>
            </h2>
            <p className="mt-2 text-sm text-slate-600 sm:text-base">
              {view === "dashboard" && "Welcome back! Here's an overview of your finances."}
              {view === "expenses" && "Record, search, review and manage your expenses."}
              {view === "budgets" && "Set your monthly spending limit and monitor your progress."}
              {view === "insights" && "Understand your spending patterns and get practical guidance."}
            </p>
          </div>
          {view === "dashboard" && (
            <button type="button" onClick={() => navigate("/expenses")} className={buttonStyle}>
              Manage Expenses
            </button>
          )}
        </div>

        {error && (

          <div

            role="alert"

            className="mt-6 flex items-start justify-between gap-3 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700"

          >

            <p>{error}</p>

            <button

              type="button"

              onClick={() => setError("")}

              aria-label="Dismiss error"

              className="font-bold"

            >

              ✕

            </button>

          </div>

        )}

        {/* Summary cards */}

        {alertCount > 0 && (view === "dashboard" || view === "expenses") && (
          <button
            type="button"
            onClick={() => navigate("/alerts")}
            className="mt-6 w-full rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-left text-sm font-semibold text-[#087F5B] transition hover:bg-emerald-100"
          >
            {alertCount} {alertCount === 1 ? "bank alert" : "bank alerts"} to review →
          </button>
        )}

        {view === "dashboard" && (
        <div className="mt-8 grid gap-5 sm:grid-cols-2 xl:grid-cols-3">

          <div className="relative overflow-hidden rounded-2xl border border-emerald-800/15 bg-gradient-to-br from-[#087F5B] via-[#087F5B] to-[#065F46] p-6 text-white shadow-lg shadow-emerald-950/10">

            <div className="absolute -right-8 -top-8 h-32 w-32 rounded-full bg-white/10 blur-2xl" />

            <div className="relative">

              <div className="flex items-center justify-between">

                <p className="text-sm font-medium text-emerald-50">Available Balance</p>

                <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-white/15 text-lg">

                  ◈

                </span>

              </div>

              <p className="mt-2 text-xs text-emerald-100">

                Manually entered · Not connected to your bank

              </p>

              <h3 className="mt-5 break-words text-2xl font-extrabold">

                {financesMoney(balance)}

              </h3>

              {editingBalance ? (

                <form className="mt-4 space-y-3" onSubmit={handleBalanceSubmit}>

                  <label htmlFor="balance-amount" className="block text-sm font-medium text-emerald-50">

                    Available balance (₦)

                  </label>

                  <input

                    id="balance-amount"

                    type="number"

                    name="balanceAmount"

                    defaultValue={balance ?? ""}

                    min="0"

                    step="any"

                    required

                    onWheel={preventWheelChange}

                    className="w-full rounded-xl border border-white/20 bg-white px-4 py-3 text-slate-800 outline-none [appearance:textfield] focus:ring-2 focus:ring-emerald-200 [&::-webkit-inner-spin-button]:appearance-none [&::-webkit-outer-spin-button]:appearance-none"

                  />

                  <div className="flex gap-2">

                    <button type="submit" className="rounded-lg bg-white px-3 py-2 text-sm font-bold text-[#087F5B]">

                      Save

                    </button>

                    <button

                      type="button"

                      onClick={() => setEditingBalance(false)}

                      className="rounded-lg border border-white/30 px-3 py-2 text-sm text-white"

                    >

                      Cancel

                    </button>

                  </div>

                </form>

              ) : (

                <button

                  type="button"

                  onClick={() => setEditingBalance(true)}

                  className="mt-4 rounded-lg bg-white/15 px-3 py-2 text-sm font-semibold text-white transition hover:bg-white/25"

                >
                  {financesStatus === "ready" && balance === null
                    ? "Add Your Balance"
                    : "Edit Balance"}

                </button>

              )}

            </div>

          </div>

          <div className={`${cardStyle} relative overflow-hidden`}>

            <div className="absolute -right-8 -top-8 h-24 w-24 rounded-full bg-teal-100 blur-2xl" />

            <div className="relative">

              <div className="flex items-center justify-between">

                <p className="text-sm font-medium text-slate-600">Total Expenses</p>

                <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-50 text-xl text-[#087F5B]">

                  ↗

                </span>

              </div>

              <h3 className="mt-6 break-words text-2xl font-extrabold text-slate-900">

                {money(totalExpenses)}

              </h3>

              <p className="mt-2 text-xs text-[#087F5B]">Across all recorded expenses</p>

            </div>

          </div>

          <div className={`${cardStyle} relative overflow-hidden`}>

            <div className="absolute -right-8 -top-8 h-24 w-24 rounded-full bg-amber-100 blur-2xl" />

            <div className="relative">

              <div className="flex items-center justify-between">

                <p className="text-sm font-medium text-slate-600">Monthly Spending</p>

                <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-amber-50 text-xl text-amber-700">

                  ◷

                </span>

              </div>

              <h3 className="mt-6 break-words text-2xl font-extrabold text-slate-900">

                {money(monthlySpending)}

              </h3>

              <p className="mt-2 text-xs text-amber-700">Spending this month</p>

            </div>

          </div>

          <div className={`${cardStyle} relative overflow-hidden`}>
            <div className="absolute -right-8 -top-8 h-24 w-24 rounded-full bg-teal-100 blur-2xl" />
            <div className="relative">
              <div className="flex items-center justify-between">
                <p className="text-sm font-medium text-slate-600">Saved This Month</p>
                <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-50 text-xl text-[#087F5B]">
                  ＋
                </span>
              </div>
              <h3 className="mt-6 break-words text-2xl font-extrabold text-[#087F5B]">
                {money(savedThisMonth)}
              </h3>
              <p className="mt-2 text-xs text-slate-500">Not counted as spending</p>
            </div>
          </div>

          <div className={`${cardStyle} relative overflow-hidden`}>

            <div className="absolute -right-8 -top-8 h-24 w-24 rounded-full bg-emerald-100 blur-2xl" />

            <div className="relative">

              <div className="flex items-center justify-between">

                <p className="text-sm font-medium text-slate-600">Budget Remaining</p>

                <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-50 text-xl text-[#087F5B]">

                  ✓

                </span>

              </div>

              <h3 className={`mt-6 break-words text-2xl font-extrabold ${budgetRemaining < 0 ? "text-red-600" : "text-[#087F5B]"}`}>

                {budgetRemaining < 0
                  ? `Over by ${money(Math.abs(budgetRemaining))}`
                  : financesMoney(budgetIsSet ? budgetRemaining : null)}

              </h3>

              <p className="mt-2 text-xs text-slate-500">Based on your monthly budget</p>

            </div>

          </div>

        </div>

        )}

        {/* Monthly budget */}

        {view === "budgets" && (
        <section id="budget" className={`${cardStyle} mt-8 scroll-mt-6`}>

          <div className="flex flex-wrap items-center justify-between gap-4">

            <div>

              <p className="text-sm font-semibold text-[#087F5B]">YOUR SPENDING PLAN</p>

              <h3 className="mt-2 text-xl font-bold text-slate-900">Monthly Budget</h3>

              <p className="mt-2 text-sm text-slate-500">

                {financesStatus === "ready" && !budgetIsSet
                  ? "Set a budget to see how much you have left each month."
                  : `Your current budget is ${financesMoney(monthlyBudget)}`}

              </p>

            </div>

            <button

              type="button"

              onClick={() => {

                setBudgetInput(budgetIsSet ? String(monthlyBudget) : "");

                setShowBudgetForm(!showBudgetForm);

              }}

              className={buttonStyle}

            >

              {showBudgetForm ? "Close" : "Set Budget"}

            </button>

          </div>

          <div className="mt-6">

            <div className="mb-2 flex justify-between gap-4 text-sm">

              <span className="text-slate-500">Monthly budget used</span>

              <span className={`font-semibold ${budgetRemaining < 0 ? "text-red-600" : "text-[#087F5B]"}`}>

                {!budgetIsSet
                  ? "—"
                  : monthlyBudget > 0
                  ? `${Math.round(budgetUsed)}%`
                  : monthlySpending > 0

                    ? "Over budget"

                    : "0%"}

              </span>

            </div>

            <div

              className="h-3 overflow-hidden rounded-full bg-emerald-50"

              role="progressbar"

              aria-label="Monthly budget used"

              aria-valuemin={0}

              aria-valuemax={100}

              aria-valuenow={monthlyBudget > 0 ? Math.min(100, Math.round(budgetUsed)) : 0}

            >

              <div

                className={`h-full rounded-full transition-all duration-500 ${budgetRemaining < 0 ? "bg-gradient-to-r from-red-500 to-rose-400" : "bg-gradient-to-r from-[#087F5B] to-emerald-400"}`}

                style={{ width: `${monthlyBudget > 0 ? Math.min(100, budgetUsed) : 0}%` }}

              />

            </div>

            {budgetRemaining < 0 && (

              <p className="mt-3 text-sm font-medium text-red-600">

                You have exceeded your monthly budget by {money(Math.abs(budgetRemaining))}.

              </p>

            )}

          </div>

          {showBudgetForm && (

            <form onSubmit={handleBudgetSubmit} className="mt-6 rounded-xl border border-emerald-900/10 bg-[#FAF9F4] p-5">

              <label htmlFor="monthly-budget" className="mb-2 block text-sm font-medium text-slate-700">

                Monthly Budget (₦)

              </label>

              <input

                id="monthly-budget"

                type="number"

                min="0"

                step="any"

                value={budgetInput}

                onChange={(event) => setBudgetInput(event.target.value)}

                onWheel={preventWheelChange}

                placeholder="e.g. 100000"

                required

                className={numberInputStyle}

              />

              <button type="submit" className={`${buttonStyle} mt-4 w-full`}>

                Save Budget

              </button>

            </form>

          )}

        </section>

        )}

        {/* Spending by category */}

        {view === "insights" && (
        <section id="insights" className={`${cardStyle} mt-8 scroll-mt-6`}>

          <p className="text-sm font-semibold text-[#087F5B]">UNDERSTAND YOUR MONEY</p>

          <h3 className="mt-2 text-xl font-bold text-slate-900">Spending by Category</h3>

          <p className="mt-2 text-sm text-slate-500">

            See how much you have spent in each category.

          </p>

          {unsortedCount > 0 && (
            <div className="mt-6 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
              <p>
                {unsortedCount} {unsortedCount === 1 ? "payment is" : "payments are"} in
                Others. Give them a category for more useful insights.
              </p>
              <button
                type="button"
                onClick={() => navigate("/sort")}
                className="font-bold underline"
              >
                Sort Payments
              </button>
            </div>
          )}

          {/* Gemini AI spending insights */}

          <div className="mt-6 rounded-2xl border border-emerald-900/10 bg-gradient-to-br from-[#F0FDF4] to-[#FAF9F4] p-5 sm:p-6">

            <div className="flex flex-wrap items-start justify-between gap-4">

              <div>

                <p className="text-xs font-bold tracking-wider text-[#087F5B]">

                  POWERED BY GEMINI

                </p>

                <h4 className="mt-2 text-lg font-bold text-slate-900">

                  Your Personal Money Coach

                </h4>

                <p className="mt-1 text-sm text-slate-600">

                  Practical guidance based on your recorded expenses.

                </p>

              </div>

              <button

                type="button"

                onClick={() => loadAIInsights(monthlyBudget)}

                disabled={aiLoading}

                className="rounded-xl border border-emerald-700/20 bg-white px-4 py-2 text-sm font-semibold text-[#087F5B] transition hover:bg-emerald-50 disabled:cursor-not-allowed disabled:opacity-60"

              >

                {aiLoading ? "Analyzing..." : "Refresh insights"}

              </button>

            </div>

            {aiLoading ? (

              <div className="mt-5 flex items-center gap-3 text-sm text-slate-600">

                <div

                  className="h-5 w-5 animate-spin rounded-full border-2 border-emerald-600 border-t-transparent"

                  role="status"

                  aria-label="Loading AI insights"

                />

                Gemini is analyzing your spending...

              </div>

            ) : aiError ? (

              <div className="mt-5">

                <p className="text-sm text-red-700">{aiError}</p>

                <button

                  type="button"

                  onClick={() => loadAIInsights(monthlyBudget)}

                  className="mt-3 text-sm font-semibold text-[#087F5B] underline"

                >

                  Try again

                </button>

              </div>

            ) : (

              <div className="mt-5 break-words text-sm leading-7 text-slate-700">

                <ReactMarkdown

                  components={{

                    h1: ({ children }) => (

                      <h1 className="mb-3 mt-5 text-xl font-bold text-slate-900 first:mt-0">

                        {children}

                      </h1>

                    ),

                    h2: ({ children }) => (

                      <h2 className="mb-3 mt-5 text-lg font-bold text-slate-900 first:mt-0">

                        {children}

                      </h2>

                    ),

                    h3: ({ children }) => (

                      <h3 className="mb-2 mt-4 text-base font-bold text-slate-900">

                        {children}

                      </h3>

                    ),

                    p: ({ children }) => (

                      <p className="mb-3 leading-7 last:mb-0">{children}</p>

                    ),

                    ul: ({ children }) => (

                      <ul className="mb-4 list-disc space-y-2 pl-6">{children}</ul>

                    ),

                    ol: ({ children }) => (

                      <ol className="mb-4 list-decimal space-y-2 pl-6">{children}</ol>

                    ),

                    li: ({ children }) => <li className="pl-1">{children}</li>,

                    strong: ({ children }) => (

                      <strong className="font-bold text-slate-900">{children}</strong>

                    ),

                  }}

                >

                  {aiInsights || "Your personalized spending insights will appear here."}

                </ReactMarkdown>

              </div>

            )}

          </div>

          {Object.keys(categorySpending).length > 0 && (

            <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">

              {categoryChartData.map(({ name: categoryName, value: categoryAmount }) => {

                const color = getCategoryColor(categoryName);

                return (

                  <div key={categoryName} className="rounded-xl border border-emerald-900/10 bg-[#FAF9F4] p-5 transition hover:border-emerald-700/30 hover:bg-emerald-50/50">

                    <div className="flex items-center gap-3">

                      <span className="h-3 w-3 rounded-full" style={{ backgroundColor: color }} />

                      <p className="text-sm font-medium text-slate-600">{categoryName}</p>

                    </div>

                    <h4 className="mt-3 break-words text-2xl font-bold text-slate-900">

                      {money(categoryAmount)}

                    </h4>

                  </div>

                );

              })}

            </div>

          )}

          {loading ? (

            <div className="mt-8 flex h-72 flex-col items-center justify-center gap-3 text-slate-500">

              <div className="h-8 w-8 animate-spin rounded-full border-4 border-emerald-600 border-t-transparent" role="status" aria-label="Loading spending chart" />

              <p>Loading spending chart...</p>

            </div>

          ) : categoryChartData.length > 0 ? (

            <div className="mt-8 h-80 rounded-xl border border-emerald-900/10 bg-[#FAF9F4] p-3">

              <ResponsiveContainer width="100%" height="100%">

                <PieChart>

                  <Pie data={categoryChartData} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={100} paddingAngle={3} label={({ percent }) => (percent >= 0.04 ? `${Math.round(percent * 100)}%` : "")} labelLine={false}>

                    {categoryChartData.map((entry) => (

                      <Cell key={`cell-${entry.name}`} fill={getCategoryColor(entry.name)} stroke="transparent" />

                    ))}

                  </Pie>

                  <Tooltip

                    formatter={(value) => money(value)}

                    contentStyle={{ backgroundColor: "#FFFFFF", border: "1px solid #D1E7D9", borderRadius: "12px", color: "#1E293B" }}

                    itemStyle={{ color: "#334155" }}

                  />

                  <Legend formatter={(value) => <span style={{ color: "#475569" }}>{value}</span>} />

                </PieChart>

              </ResponsiveContainer>

            </div>

          ) : (

            <p className="mt-6 rounded-xl bg-[#FAF9F4] p-5 text-sm text-slate-500">

              Add an expense to see your category chart.

            </p>

          )}

        </section>

        )}

        {/* Recent transactions */}

        {view === "expenses" && (
        <section id="transactions" className={`${cardStyle} mt-8 scroll-mt-6`}>

          <div className="flex flex-wrap items-center justify-between gap-4">

            <div>

              <p className="text-sm font-semibold text-[#087F5B]">YOUR MONEY ACTIVITY</p>

              <h3 className="mt-2 text-xl font-bold text-slate-900">Recent Transactions</h3>

              <p className="mt-2 text-sm text-slate-500">

                Your latest expenses saved in the database.

              </p>

            </div>

            <div className="flex flex-wrap gap-3">
              {!showExpenseForm && (
                <button
                  type="button"
                  onClick={() => {
                    resetExpenseForm();
                    setError("");
                    setShowExpenseForm(true);
                    setShowAlertReader(true);
                  }}
                  className={secondaryButtonStyle}
                >
                  Paste Bank Alert
                </button>
              )}

              {!showExpenseForm && (
                <button
                  type="button"
                  onClick={() => navigate("/statement")}
                  className={secondaryButtonStyle}
                >
                  Upload Statement
                </button>
              )}

              {!showExpenseForm && (
                <button
                  type="button"
                  onClick={() => navigate("/alerts")}
                  className={secondaryButtonStyle}
                >
                  Automatic Alerts
                </button>
              )}

              {!showExpenseForm && expenses.length > 0 && (
                <button
                  type="button"
                  onClick={() => navigate("/sort")}
                  className={secondaryButtonStyle}
                >
                  Sort Payments
                </button>
              )}

              <button

              type="button"

              onClick={() => {

                if (showExpenseForm) {

                  resetExpenseForm();

                } else {

                  setError("");

                  setExpenseName("");

                  setAmount("");

                  setCategory("");

                  setDate(getToday());

                  setEditingExpenseId(null);

                  setShowExpenseForm(true);

                }

              }}

              className={buttonStyle}

            >

              {showExpenseForm ? "Close Form" : "+ Add Expense"}

            </button>
            </div>

          </div>

          {showExpenseForm && (

            <div id="expense-form" className="mt-6 scroll-mt-6 rounded-2xl border border-emerald-800/15 bg-[#FAF9F4] p-5 sm:p-6">

              <h4 className="text-lg font-bold text-slate-900">

                {editingExpenseId !== null ? "Edit Expense" : "Add New Expense"}

              </h4>

              <p className="mt-2 text-sm text-slate-500">Enter your expense details below.</p>

              {showAlertReader && editingExpenseId === null && (
                <BankAlertReader apiFetch={apiFetch} onRead={fillFromAlert} />
              )}

              <form onSubmit={handleSubmit} className="mt-5 grid gap-5 sm:grid-cols-2">

                <div>

                  <label htmlFor="expense-name" className="mb-2 block text-sm font-medium text-slate-700">Expense Name</label>

                  <input

                    id="expense-name"

                    type="text"

                    value={expenseName}

                    onChange={(event) => setExpenseName(event.target.value)}

                    placeholder="e.g. Groceries"

                    required

                    maxLength={100}

                    className={inputStyle}

                  />

                </div>

                <div>

                  <label htmlFor="expense-amount" className="mb-2 block text-sm font-medium text-slate-700">Amount (₦)</label>

                  <input

                    id="expense-amount"

                    type="number"

                    min="0.01"

                    step="any"

                    inputMode="decimal"

                    value={amount}

                    onChange={(event) => setAmount(event.target.value)}

                    onWheel={preventWheelChange}

                    placeholder="e.g. 2000"

                    required

                    className={numberInputStyle}

                  />

                  <p className="mt-2 text-xs text-slate-500">

                    Scrolling the page over this field will not change your amount.

                  </p>

                </div>

                <div>

                  <label htmlFor="expense-category" className="mb-2 block text-sm font-medium text-slate-700">Category</label>

                  <select id="expense-category" value={category} onChange={(event) => setCategory(event.target.value)} required className={inputStyle}>

                    <option value="">Select a category</option>

                    {expenseCategories.map((item) => <option key={item} value={item}>{item}</option>)}

                  </select>

                </div>

                <div>

                  <label htmlFor="expense-date" className="mb-2 block text-sm font-medium text-slate-700">Date</label>

                  <input id="expense-date" type="date" value={date} onChange={(event) => setDate(event.target.value)} onClick={openDatePicker} required className={`${inputStyle} min-h-[48px] cursor-pointer`} />

                  <p className="mt-2 text-xs text-slate-500">

                    Defaults to today. Use the calendar to choose another date.

                  </p>

                </div>

                <div className="flex flex-col gap-3 sm:col-span-2 sm:flex-row">

                  <button type="submit" disabled={saving} className={`${buttonStyle} flex-1`}>

                    {saving ? "Saving..." : editingExpenseId !== null ? "Update Expense" : "Save Expense"}

                  </button>

                  <button type="button" onClick={resetExpenseForm} disabled={saving} className={secondaryButtonStyle}>

                    Cancel

                  </button>

                </div>

              </form>

            </div>

          )}

          <div className="mt-6 grid gap-4 sm:grid-cols-2">

            <input

              type="text"

              value={searchTerm}

              onChange={(event) => setSearchTerm(event.target.value)}

              placeholder="Search expenses..."

              aria-label="Search expenses"

              className={inputStyle}

            />

            <select value={filterCategory} onChange={(event) => setFilterCategory(event.target.value)} aria-label="Filter expenses by category" className={inputStyle}>

              <option value="">All categories</option>

              {expenseCategories.map((item) => <option key={item} value={item}>{item}</option>)}

            </select>

          </div>

          <div className="mt-6 divide-y divide-emerald-900/10">

            {loading ? (

              <div className="flex items-center gap-3 py-8 text-slate-500">

                <div className="h-5 w-5 animate-spin rounded-full border-2 border-emerald-600 border-t-transparent" role="status" aria-label="Loading expenses" />

                <p>Loading your expenses from FinanceAI...</p>

              </div>

            ) : filteredExpenses.length === 0 ? (

              <p className="rounded-xl bg-[#FAF9F4] py-8 text-center text-slate-500">

                No expenses found. Add an expense to get started.

              </p>

            ) : (

              filteredExpenses.map((expense) => {

                const color = getCategoryColor(expense.category || "Others");

                return (

                  <div key={expense.id} className="flex flex-wrap items-center justify-between gap-4 py-5 transition hover:bg-emerald-50/40">

                    <div className="flex min-w-0 items-center gap-4">

                      <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl text-lg font-bold" style={{ backgroundColor: `${color}18`, color }}>

                        {String(expense.name || "?").charAt(0).toUpperCase()}

                      </div>

                      <div className="min-w-0">

                        <h4 className="break-words font-semibold text-slate-900">{expense.name}</h4>

                        <p className="mt-1 text-sm text-slate-600">{expense.category || "Others"}</p>

                        <p className="mt-1 text-xs text-slate-500">{expense.date}</p>

                      </div>

                    </div>

                    <div className="flex flex-wrap items-center gap-2 sm:gap-4">

                      <p className="font-bold text-slate-900">-{money(expense.amount)}</p>

                      <button type="button" onClick={() => handleEditExpense(expense)} className="rounded-lg px-3 py-2 text-sm font-semibold text-[#087F5B] transition hover:bg-emerald-50">

                        Edit

                      </button>

                      <button type="button" onClick={() => { setExpenseToDelete(expense); setError(""); }} className="rounded-lg px-3 py-2 text-sm font-semibold text-red-600 transition hover:bg-red-50">

                        Delete

                      </button>

                    </div>

                  </div>

                );

              })

            )}

          </div>

        </section>

        )}

        <footer className="py-8 text-center text-xs text-slate-500">

          FinanceAI · Make smarter decisions with your money.

        </footer>

      </div>

      {/* Delete confirmation */}

      {expenseToDelete && (

        <div

          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/45 p-4 backdrop-blur-sm"

          onMouseDown={(event) => {

            if (event.target === event.currentTarget && !deleting) {

              setExpenseToDelete(null);

            }

          }}

        >

          <div

            role="dialog"

            aria-modal="true"

            aria-labelledby="delete-modal-title"

            aria-describedby="delete-modal-description"

            className="w-full max-w-md rounded-3xl border border-emerald-900/10 bg-white p-6 shadow-2xl sm:p-8"

          >

            <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-red-50 text-2xl text-red-600">

              <span aria-hidden="true">!</span>

            </div>

            <h3 id="delete-modal-title" className="mt-5 text-xl font-extrabold text-slate-900">

              Delete this expense?

            </h3>

            <p id="delete-modal-description" className="mt-3 text-sm leading-6 text-slate-600">

              Are you sure you want to delete{" "}

              <span className="font-semibold text-slate-900">{expenseToDelete.name}</span>{" "}

              ({money(expenseToDelete.amount)})? This action cannot be undone.

            </p>

            <div className="mt-7 flex flex-col-reverse gap-3 sm:flex-row sm:justify-end">

              <button type="button" disabled={deleting} onClick={() => setExpenseToDelete(null)} className={secondaryButtonStyle}>

                Cancel

              </button>

              <button type="button" disabled={deleting} onClick={handleDeleteExpense} className="rounded-xl bg-red-600 px-5 py-3 font-semibold text-white transition hover:bg-red-700 disabled:cursor-not-allowed disabled:opacity-60">

                {deleting ? "Deleting..." : "Delete Expense"}

              </button>

            </div>

          </div>

        </div>

      )}

    </>

  );

}

export default Dashboard;