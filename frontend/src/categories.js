export const SAVINGS = "Savings";
export const NOT_SPENDING = "Not spending";

export const expenseCategories = [
  "Airtime",
  "Bank Charges",
  "Business",
  "Cash Withdrawal",
  "Clothing",
  "Education",
  "Entertainment",
  "Family & Friends",
  "Food",
  "Giving",
  "Healthcare",
  "Housing",
  "Loans & Cooperative",
  "Personal Care",
  SAVINGS,
  "Transport",
  "Utilities",
  "Others",
  NOT_SPENDING,
];

// Savings and transfers to yourself are money you still have.
export function countsAsSpending(expense) {
  return expense.category !== SAVINGS && expense.category !== NOT_SPENDING;
}
