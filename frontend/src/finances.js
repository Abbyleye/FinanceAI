const API_URL = (import.meta.env.VITE_API_URL || "http://127.0.0.1:8000").replace(/\/$/, "");

// A figure is null until the user sets it.
async function readFinances(response, errorMessage) {
  if (!response.ok) {
    throw new Error(errorMessage);
  }

  const data = await response.json();

  return {
    budget: data.monthly_budget,
    balance: data.available_balance,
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
