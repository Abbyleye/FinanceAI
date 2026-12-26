import { useNavigate } from "react-router-dom";

// A fetch function that adds the login token and returns to the login
// page when the session has expired.
export function useApiFetch() {
  const navigate = useNavigate();

  return async function apiFetch(url, options = {}) {
    const headers = new Headers(options.headers || {});
    headers.set(
      "Authorization",
      `Bearer ${sessionStorage.getItem("financeai_access_token")}`
    );

    const response = await fetch(url, { ...options, headers });

    if (response.status === 401) {
      sessionStorage.removeItem("financeai_access_token");
      sessionStorage.removeItem("financeai_user");
      navigate("/login", { replace: true });
      throw new Error("Your login session has expired. Please log in again.");
    }

    return response;
  };
}
