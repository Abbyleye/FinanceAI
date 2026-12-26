export function money(value) {
  return `₦${Number(value).toLocaleString("en-NG", { maximumFractionDigits: 2 })}`;
}
