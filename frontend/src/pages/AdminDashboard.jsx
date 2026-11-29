
import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Users,
  UserCheck,
  ShieldCheck,
  RefreshCw,
  LockKeyhole,
  AlertCircle,
  Search,
  UserRound,
  ClipboardList,
} from "lucide-react";

const API_URL = (
  import.meta.env.VITE_API_URL || "http://127.0.0.1:8000"
).replace(/\/$/, "");

function AdminDashboard() {
  const navigate = useNavigate();

  const [overview, setOverview] = useState(null);
  const [administrators, setAdministrators] = useState([]);
  const [users, setUsers] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [auditLogsError, setAuditLogsError] = useState("");
  const [canManageAdministrators, setCanManageAdministrators] =
    useState(false);
const [updatingUserId, setUpdatingUserId] = useState(null);

  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [accessDenied, setAccessDenied] = useState(false);

  const loadAdminData = useCallback(async () => {
    const token = sessionStorage.getItem("financeai_access_token");

    if (!token) {
      navigate("/login", { replace: true });
      return;
    }

    setLoading(true);
    setError("");
    setAccessDenied(false);

    const headers = {
      Authorization: `Bearer ${token}`,
    };

    try {
      const overviewResponse = await fetch(
        `${API_URL}/admin/overview`,
        { headers }
      );

      const overviewData = await overviewResponse.json().catch(() => ({}));

      if (overviewResponse.status === 401) {
        sessionStorage.removeItem("financeai_access_token");
        sessionStorage.removeItem("financeai_user");
        navigate("/login", { replace: true });
        return;
      }

      if (overviewResponse.status === 403) {
        setAccessDenied(true);
        return;
      }

      if (!overviewResponse.ok) {
        throw new Error(
          overviewData.detail || "Unable to load platform overview."
        );
      }

      setOverview(overviewData);

      const usersResponse = await fetch(
        `${API_URL}/admin/users`,
        { headers }
      );

      const usersData = await usersResponse.json().catch(() => ({}));

      if (usersResponse.status === 401) {
        sessionStorage.removeItem("financeai_access_token");
        sessionStorage.removeItem("financeai_user");
        navigate("/login", { replace: true });
        return;
      }

      if (!usersResponse.ok) {
        throw new Error(
          usersData.detail || "Unable to load registered users."
        );
      }

      setUsers(usersData.users || []);

      const adminResponse = await fetch(
        `${API_URL}/admin/administrators`,
        { headers }
      );

      if (adminResponse.status === 200) {
        const adminData = await adminResponse.json();
        setAdministrators(adminData.administrators || []);
        setCanManageAdministrators(true);

        const auditResponse = await fetch(
          `${API_URL}/admin/audit-logs`,
          { headers }
        );

        const auditData = await auditResponse.json().catch(() => ({}));

        if (auditResponse.status === 401) {
          sessionStorage.removeItem("financeai_access_token");
          sessionStorage.removeItem("financeai_user");
          navigate("/login", { replace: true });
          return;
        }

        if (auditResponse.ok) {
          setAuditLogs(auditData.audit_logs || []);
          setAuditLogsError("");
        } else {
          setAuditLogsError(
            auditData.detail || "Unable to load audit logs."
          );
        }
      } else if (adminResponse.status === 403) {
        setAdministrators([]);
        setCanManageAdministrators(false);
        setAuditLogs([]);
        setAuditLogsError("");
      } else if (adminResponse.status === 401) {
        sessionStorage.removeItem("financeai_access_token");
        sessionStorage.removeItem("financeai_user");
        navigate("/login", { replace: true });
        return;
      } else {
        throw new Error("Unable to load administrator information.");
      }
    } catch (err) {
      setError(
        err.message === "Failed to fetch"
          ? "Cannot connect to FinanceAI. Check that the backend is running."
          : err.message
      );
    } finally {
      setLoading(false);
    }
  }, [navigate]);

  useEffect(() => {
    loadAdminData();
  }, [loadAdminData]);



  async function handleAccountStatusChange(user) {
    const action = user.is_active ? "deactivate" : "activate";

    const confirmed = window.confirm(
      `Are you sure you want to ${action} ${user.full_name || user.email}?`
    );

    if (!confirmed) return;

    const token = sessionStorage.getItem("financeai_access_token");

    if (!token) {
      navigate("/login", { replace: true });
      return;
    }

    setUpdatingUserId(user.id);
    setError("");

    try {
      const response = await fetch(
        `${API_URL}/admin/users/${user.id}/status`,
        {
          method: "PATCH",
          headers: {
            Authorization: `Bearer ${token}`,
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            is_active: !user.is_active,
          }),
        }
      );

      const data = await response.json().catch(() => ({}));

      if (response.status === 401) {
        sessionStorage.removeItem("financeai_access_token");
        sessionStorage.removeItem("financeai_user");
        navigate("/login", { replace: true });
        return;
      }

      if (!response.ok) {
        throw new Error(
          data.detail || "Unable to update account status."
        );
      }

      await loadAdminData();
    } catch (err) {
      setError(
        err.message === "Failed to fetch"
          ? "Cannot connect to FinanceAI. Check that the backend is running."
          : err.message
      );
    } finally {
      setUpdatingUserId(null);
    }
  }

  async function handleRoleChange(user) {
    const isAdmin = user.role === "admin";
    const newRole = isAdmin ? "user" : "admin";
    const action = isAdmin ? "remove administrator privileges from" : "make";

    const confirmed = window.confirm(
      isAdmin
        ? `Are you sure you want to remove administrator privileges from ${user.full_name || user.email}?`
        : `Are you sure you want to make ${user.full_name || user.email} an administrator?`
    );

    if (!confirmed) return;

    const token = sessionStorage.getItem("financeai_access_token");

    if (!token) {
      navigate("/login", { replace: true });
      return;
    }

    setUpdatingUserId(user.id);
    setError("");

    try {
      const response = await fetch(
        `${API_URL}/admin/users/${user.id}/role`,
        {
          method: "PATCH",
          headers: {
            Authorization: `Bearer ${token}`,
            "Content-Type": "application/json",
          },
          body: JSON.stringify({ role: newRole }),
        }
      );

      const data = await response.json().catch(() => ({}));

      if (response.status === 401) {
        sessionStorage.removeItem("financeai_access_token");
        sessionStorage.removeItem("financeai_user");
        navigate("/login", { replace: true });
        return;
      }

      if (!response.ok) {
        throw new Error(data.detail || "Unable to update administrator role.");
      }

      await loadAdminData();
    } catch (err) {
      setError(
        err.message === "Failed to fetch"
          ? "Cannot connect to FinanceAI. Check that the backend is running."
          : err.message
      );
    } finally {
      setUpdatingUserId(null);
    }
  }

    const filteredUsers = users.filter((user) => {
    const searchTerm = search.trim().toLowerCase();

    if (!searchTerm) return true;

    return (
      user.full_name?.toLowerCase().includes(searchTerm) ||
      user.email?.toLowerCase().includes(searchTerm)
    );
  });

  function formatDate(value) {
    if (!value) return "Not available";

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) return "Not available";

    return date.toLocaleDateString("en-NG", {
      day: "numeric",
      month: "short",
      year: "numeric",
    });
  }

  if (loading) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center">
        <div className="text-center">
          <RefreshCw
            size={30}
            className="mx-auto animate-spin text-[#087F5B]"
          />
          <p className="mt-3 text-sm text-slate-500">
            Loading administration dashboard...
          </p>
        </div>
      </div>
    );
  }

  if (accessDenied) {
    return (
      <div className="mx-auto mt-16 max-w-lg rounded-2xl border border-red-200 bg-white p-8 text-center shadow-sm">
        <LockKeyhole size={42} className="mx-auto text-red-500" />
        <h1 className="mt-4 text-xl font-bold text-slate-900">
          Administrator Access Required
        </h1>
        <p className="mt-2 text-sm leading-6 text-slate-600">
          Your account does not have permission to access this area.
        </p>
        <button
          onClick={() => navigate("/dashboard")}
          className="mt-6 rounded-xl bg-[#087F5B] px-5 py-3 text-sm font-semibold text-white hover:bg-emerald-800"
        >
          Return to Dashboard
        </button>
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-2xl border border-red-200 bg-white p-6">
        <div className="flex items-center gap-3 text-red-600">
          <AlertCircle size={22} />
          <p className="font-semibold">Something went wrong</p>
        </div>
        <p className="mt-3 text-sm text-slate-600">{error}</p>
        <button
          onClick={loadAdminData}
          className="mt-5 rounded-xl bg-[#087F5B] px-5 py-3 text-sm font-semibold text-white"
        >
          Try Again
        </button>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-7xl space-y-8">
      <header className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <p className="text-xs font-bold uppercase tracking-[0.2em] text-[#087F5B]">
            Platform Management
          </p>
          <h1 className="mt-2 text-3xl font-extrabold text-slate-900">
            Admin Dashboard
          </h1>
          <p className="mt-2 text-sm text-slate-500">
            Monitor and manage the FinanceAI platform.
          </p>
        </div>

        <button
          onClick={loadAdminData}
          className="flex items-center justify-center gap-2 rounded-xl border border-emerald-900/10 bg-white px-4 py-3 text-sm font-semibold text-slate-700 shadow-sm transition hover:bg-emerald-50"
        >
          <RefreshCw size={17} />
          Refresh Data
        </button>
      </header>

      {/* Platform overview */}
      <section className="grid gap-5 sm:grid-cols-2">
        <div className="rounded-2xl border border-emerald-900/10 bg-white p-6 shadow-sm">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-slate-500">
                Total Registered Users
              </p>
              <p className="mt-3 text-4xl font-extrabold text-slate-900">
                {overview?.total_users ?? 0}
              </p>
            </div>
            <div className="rounded-2xl bg-emerald-50 p-4 text-[#087F5B]">
              <Users size={28} />
            </div>
          </div>
          <p className="mt-4 text-xs text-slate-500">
            Total accounts registered on FinanceAI.
          </p>
        </div>

        <div className="rounded-2xl border border-emerald-900/10 bg-white p-6 shadow-sm">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-medium text-slate-500">
                Active Users
              </p>
              <p className="mt-3 text-4xl font-extrabold text-slate-900">
                {overview?.active_users ?? 0}
              </p>
            </div>
            <div className="rounded-2xl bg-blue-50 p-4 text-blue-600">
              <UserCheck size={28} />
            </div>
          </div>
          <p className="mt-4 text-xs text-slate-500">
            Accounts currently marked as active.
          </p>
        </div>
      </section>

      {/* User management */}
      <section className="overflow-hidden rounded-2xl border border-emerald-900/10 bg-white shadow-sm">
        <div className="border-b border-slate-100 p-6">
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
            <div>
              <div className="flex items-center gap-2">
                <Users size={21} className="text-[#087F5B]" />
                <h2 className="text-lg font-bold text-slate-900">
                  User Management
                </h2>
              </div>
              <p className="mt-2 text-sm text-slate-500">
                View and search registered FinanceAI accounts.
              </p>
            </div>

            <span className="w-fit rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-[#087F5B]">
              {users.length} Registered
            </span>
          </div>

          <div className="relative mt-5">
            <Search
              size={19}
              className="absolute left-4 top-1/2 -translate-y-1/2 text-slate-400"
            />
            <input
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search by name or email..."
              className="w-full rounded-xl border border-slate-200 bg-slate-50 py-3 pl-11 pr-4 text-sm text-slate-800 outline-none transition placeholder:text-slate-400 focus:border-[#087F5B] focus:bg-white focus:ring-2 focus:ring-emerald-100"
            />
          </div>
        </div>

        {filteredUsers.length === 0 ? (
          <div className="p-10 text-center">
            <UserRound
              size={36}
              className="mx-auto text-slate-300"
            />
            <p className="mt-3 font-semibold text-slate-700">
              {search.trim()
                ? "No matching users found"
                : "No registered users yet"}
            </p>
            <p className="mt-1 text-sm text-slate-500">
              {search.trim()
                ? "Try another name or email address."
                : "Registered accounts will appear here."}
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[850px] text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-6 py-4 font-semibold">User</th>
                  <th className="px-6 py-4 font-semibold">Email</th>
                  <th className="px-6 py-4 font-semibold">Role</th>
                  <th className="px-6 py-4 font-semibold">Status</th>
                  <th className="px-6 py-4 font-semibold">Date Joined</th>
                  <th className="px-6 py-4 font-semibold">Actions</th>
                </tr>
              </thead>

              <tbody className="divide-y divide-slate-100">
                {filteredUsers.map((user) => (
                  <tr
                    key={user.id}
                    className="transition hover:bg-slate-50"
                  >
                    <td className="px-6 py-4">
                      <div className="flex items-center gap-3">
                        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-emerald-50 font-bold text-[#087F5B]">
                          {user.full_name?.charAt(0)?.toUpperCase() || "U"}
                        </div>
                        <span className="font-semibold text-slate-800">
                          {user.full_name || "Unnamed User"}
                        </span>
                      </div>
                    </td>

                    <td className="px-6 py-4 text-slate-600">
                      {user.email}
                    </td>

                    <td className="px-6 py-4">
                      <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold capitalize text-slate-700">
                        {user.role?.replaceAll("_", " ") || "user"}
                      </span>
                    </td>

                    <td className="px-6 py-4">
                      <span
                        className={`rounded-full px-3 py-1 text-xs font-semibold ${
                          user.is_active
                            ? "bg-emerald-50 text-emerald-700"
                            : "bg-red-50 text-red-700"
                        }`}
                      >
                        {user.is_active ? "Active" : "Inactive"}
                      </span>
                    </td>

                    <td className="px-6 py-4 text-slate-600">
                      {formatDate(user.created_at)}
                    </td>
                    <td className="px-6 py-4">
                      {canManageAdministrators && user.role !== "super_admin" ? (
                        <div className="flex flex-col items-start gap-2">
                          <button
                            type="button"
                            onClick={() => handleAccountStatusChange(user)}
                            disabled={updatingUserId === user.id}
                            className={`rounded-lg px-4 py-2 text-xs font-semibold transition disabled:cursor-not-allowed disabled:opacity-50 ${
                              user.is_active
                                ? "bg-red-50 text-red-700 hover:bg-red-100"
                                : "bg-emerald-50 text-emerald-700 hover:bg-emerald-100"
                            }`}
                          >
                            {updatingUserId === user.id
                              ? "Updating..."
                              : user.is_active
                                ? "Deactivate"
                                : "Activate"}
                          </button>

                          <button
                            type="button"
                            onClick={() => handleRoleChange(user)}
                            disabled={updatingUserId === user.id}
                            className={`rounded-lg px-4 py-2 text-xs font-semibold transition disabled:cursor-not-allowed disabled:opacity-50 ${
                              user.role === "admin"
                                ? "bg-amber-50 text-amber-700 hover:bg-amber-100"
                                : "bg-indigo-50 text-indigo-700 hover:bg-indigo-100"
                            }`}
                          >
                            {updatingUserId === user.id
                              ? "Updating..."
                              : user.role === "admin"
                                ? "Remove Admin"
                                : "Make Admin"}
                          </button>
                        </div>
                      ) : (
                        <span className="text-xs text-slate-400">Protected</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        <div className="border-t border-slate-100 px-6 py-4">
          <p className="text-xs text-slate-500">
            Showing {filteredUsers.length} of {users.length} users.
          </p>
        </div>
      </section>

      {/* Administrator accounts */}
      {canManageAdministrators && (
        <section className="overflow-hidden rounded-2xl border border-emerald-900/10 bg-white shadow-sm">
          <div className="flex flex-col justify-between gap-3 border-b border-slate-100 p-6 sm:flex-row sm:items-center">
            <div>
              <div className="flex items-center gap-2">
                <ShieldCheck size={21} className="text-[#087F5B]" />
                <h2 className="text-lg font-bold text-slate-900">
                  Administrator Accounts
                </h2>
              </div>
              <p className="mt-2 text-sm text-slate-500">
                View accounts with platform administration privileges.
              </p>
            </div>
            <span className="w-fit rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-[#087F5B]">
              Super Admin
            </span>
          </div>

          {administrators.length === 0 ? (
            <p className="p-6 text-sm text-slate-500">
              No administrator accounts found.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[550px] text-left text-sm">
                <thead className="bg-slate-50 text-xs uppercase tracking-wider text-slate-500">
                  <tr>
                    <th className="px-6 py-4 font-semibold">Name</th>
                    <th className="px-6 py-4 font-semibold">Email</th>
                    <th className="px-6 py-4 font-semibold">Role</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {administrators.map((administrator) => (
                    <tr key={administrator.id}>
                      <td className="px-6 py-4 font-semibold text-slate-800">
                        {administrator.full_name}
                      </td>
                      <td className="px-6 py-4 text-slate-600">
                        {administrator.email}
                      </td>
                      <td className="px-6 py-4">
                        <span className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-[#087F5B]">
                          {administrator.role.replace("_", " ")}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}

      {/* Security and audit logs */}
      {canManageAdministrators && (
        <section className="overflow-hidden rounded-2xl border border-emerald-900/10 bg-white shadow-sm">
          <div className="flex flex-col justify-between gap-3 border-b border-slate-100 p-6 sm:flex-row sm:items-center">
            <div>
              <div className="flex items-center gap-2">
                <ClipboardList size={21} className="text-[#087F5B]" />
                <h2 className="text-lg font-bold text-slate-900">
                  Security & Audit Logs
                </h2>
              </div>
              <p className="mt-2 text-sm text-slate-500">
                Review account status changes and administrator role changes.
              </p>
            </div>
            <span className="w-fit rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-[#087F5B]">
              {auditLogs.length} records
            </span>
          </div>

          {auditLogsError ? (
            <div className="m-6 rounded-xl bg-red-50 p-4 text-sm text-red-700">
              {auditLogsError}
            </div>
          ) : auditLogs.length === 0 ? (
            <p className="p-6 text-sm text-slate-500">
              No account activity has been recorded yet.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[1250px] text-left text-sm">
                <thead className="bg-slate-50 text-xs uppercase tracking-wider text-slate-500">
                  <tr>
                    <th className="px-6 py-4 font-semibold">Date & Time</th>
                    <th className="px-6 py-4 font-semibold">Administrator</th>
                    <th className="px-6 py-4 font-semibold">Affected Account</th>
                    <th className="px-6 py-4 font-semibold">Action</th>
                    <th className="px-6 py-4 font-semibold">Previous Status</th>
                    <th className="px-6 py-4 font-semibold">New Status</th>
                    <th className="px-6 py-4 font-semibold">Previous Role</th>
                    <th className="px-6 py-4 font-semibold">New Role</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {auditLogs.map((log) => (
                    <tr key={log.id}>
                      <td className="whitespace-nowrap px-6 py-4 text-slate-600">
                        {log.created_at
                          ? new Date(log.created_at).toLocaleString("en-NG", {
                              dateStyle: "medium",
                              timeStyle: "short",
                            })
                          : "—"}
                      </td>
                      <td className="px-6 py-4">
                        <p className="font-semibold text-slate-800">
                          {log.actor.full_name || "Unnamed administrator"}
                        </p>
                        <p className="text-xs text-slate-500">
                          {log.actor.email}
                        </p>
                      </td>
                      <td className="px-6 py-4">
                        <p className="font-semibold text-slate-800">
                          {log.target.full_name || "Unnamed user"}
                        </p>
                        <p className="text-xs text-slate-500">
                          {log.target.email}
                        </p>
                      </td>
                      <td className="px-6 py-4">
                        <span className={`rounded-full px-3 py-1 text-xs font-semibold ${
                          log.action === "role_changed"
                            ? "bg-indigo-50 text-indigo-700"
                            : log.action === "activated"
                              ? "bg-emerald-50 text-emerald-700"
                              : "bg-red-50 text-red-700"
                        }`}>
                          {log.action}
                        </span>
                      </td>
                      <td className="px-6 py-4">
                        {log.previous_is_active ? "Active" : "Inactive"}
                      </td>
                      <td className="px-6 py-4">
                        <span className={`rounded-full px-3 py-1 text-xs font-semibold ${
                          log.new_is_active
                            ? "bg-emerald-50 text-emerald-700"
                            : "bg-red-50 text-red-700"
                        }`}>
                          {log.new_is_active ? "Active" : "Inactive"}
                        </span>
                      </td>
                      <td className="px-6 py-4 capitalize text-slate-600">
                        {log.previous_role?.replaceAll("_", " ") || "—"}
                      </td>
                      <td className="px-6 py-4 capitalize text-slate-600">
                        {log.new_role?.replaceAll("_", " ") || "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div className="border-t border-slate-100 px-6 py-4">
            <p className="text-xs text-slate-500">
              Showing the latest {auditLogs.length} audit records.
            </p>
          </div>
        </section>
      )}

      <section className="rounded-2xl border border-emerald-900/10 bg-gradient-to-br from-emerald-50 to-white p-6">
        <h2 className="font-bold text-slate-900">
          Platform Administration
        </h2>
        <p className="mt-2 text-sm leading-6 text-slate-600">
          Account activation, deactivation, administrator access, and audit
          logging are now available. Additional security monitoring features
          will be introduced in future development stages.
        </p>
      </section>
    </div>
  );
}

export default AdminDashboard;
