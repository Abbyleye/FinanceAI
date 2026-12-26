import { expenseCategories } from "../categories";
import { money } from "../money";

const fieldStyle =
  "w-full rounded-lg border border-emerald-900/15 bg-white px-3 py-2 text-sm text-slate-800 outline-none focus:border-[#087F5B] focus:ring-2 focus:ring-emerald-600/15";

function showDate(value) {
  return new Date(`${value}T00:00:00`).toLocaleDateString("en-NG", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

// A checklist of payments to edit and approve. Each payment needs a unique
// "key" and a "group", which links payments to the same person or shop.
function PaymentList({ payments, setPayments, notes, onDismiss }) {
  const selected = payments.filter((payment) => payment.selected);

  function updatePayment(key, changes) {
    setPayments((current) =>
      current.map((payment) =>
        payment.key === key ? { ...payment, ...changes } : payment
      )
    );
  }

  // Choosing a category for one payment applies it to the same name.
  function updateCategory(group, category) {
    setPayments((current) =>
      current.map((payment) =>
        payment.group === group ? { ...payment, category } : payment
      )
    );
  }

  return (
    <>
      <label className="mt-6 flex items-center gap-3 text-sm font-semibold text-slate-700">
        <input
          type="checkbox"
          checked={selected.length === payments.length}
          onChange={(event) =>
            setPayments((current) =>
              current.map((payment) => ({ ...payment, selected: event.target.checked }))
            )
          }
          className="h-5 w-5 accent-[#087F5B]"
        />
        Select all
      </label>

      <ul className="mt-3 divide-y divide-emerald-900/10 rounded-2xl border border-emerald-900/10 bg-white shadow-sm">
        {payments.map((payment) => (
          <li
            key={payment.key}
            className={`grid grid-cols-[auto_1fr_auto] items-center gap-3 p-4 sm:grid-cols-[auto_1fr_10rem_7rem] ${payment.selected ? "" : "bg-slate-50"}`}
          >
            <input
              type="checkbox"
              aria-label={`Add ${payment.name}, ${money(payment.amount)}`}
              checked={payment.selected}
              onChange={(event) =>
                updatePayment(payment.key, { selected: event.target.checked })
              }
              className="h-5 w-5 accent-[#087F5B]"
            />

            <div className="min-w-0">
              <input
                aria-label="Name"
                value={payment.name}
                maxLength={100}
                onChange={(event) =>
                  updatePayment(payment.key, { name: event.target.value })
                }
                className={fieldStyle}
              />
              <p className="mt-1 text-xs text-slate-500">
                {showDate(payment.date)}
                {payment.app_name && ` · ${payment.app_name}`}
                {notes[payment.status] && (
                  <span className="font-semibold text-amber-700">
                    {" "}· {notes[payment.status]}
                  </span>
                )}
              </p>
            </div>

            <p className="text-right text-sm font-bold text-slate-900 sm:order-last">
              {money(payment.amount)}
            </p>

            <select
              aria-label="Category"
              value={payment.category}
              onChange={(event) => updateCategory(payment.group, event.target.value)}
              className={`${fieldStyle} col-span-2 col-start-2 sm:col-span-1 sm:col-start-auto`}
            >
              {!expenseCategories.includes(payment.category) && (
                <option value={payment.category}>{payment.category}</option>
              )}
              {expenseCategories.map((category) => (
                <option key={category} value={category}>
                  {category}
                </option>
              ))}
            </select>

            {onDismiss && (
              <button
                type="button"
                onClick={() => onDismiss(payment)}
                className="col-start-2 justify-self-start text-sm font-semibold text-slate-500 underline hover:text-red-600"
              >
                Dismiss
              </button>
            )}
          </li>
        ))}
      </ul>
    </>
  );
}

export default PaymentList;
