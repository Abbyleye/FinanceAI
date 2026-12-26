const API_URL = (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

// Shown until a user sets their own figures.
const DEFAULT_BUDGET = 100000;
const DEFAULT_BALANCE = 250000;

async function readFinances(response, errorMessage) {
  if (!response.ok) {
    throw new Error(errorMessage);
  }

  const data = await response.json();

  return {
    budget: data.monthly_budget ?? DEFAULT_BUDGET,
    balance: data.available_balance ?? DEFAULT_BALANCE,
  };
}

// apiFetch is the page's own fetch function, which adds the login token.
export async function loadFinances(apiFetch) {
  const response = await apiFetch(`${API_URL}/me/finances`);

  return readFinances(response, "FinanceAI could not load your budget and balance.");
}

export async function saveFinances(apiFetch, changes) {
  const response = await apiFetch(`${API_URL}/me/finances`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(changes),
  });

  return readFinances(response, "FinanceAI could not save this. Please try again.");
}
