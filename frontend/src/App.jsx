
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";

import Home from "./pages/Home";
import Login from "./pages/Login";
import Register from "./pages/Register";
import Dashboard from "./pages/Dashboard";
import DashboardLayout from "./pages/DashboardLayout";
import ForgotPassword from "./pages/ForgotPassword";
import ResetPassword from "./pages/ResetPassword";
import Profile from "./pages/Profile";
import Settings from "./pages/Settings";
import BankAlerts from "./pages/BankAlerts";
import SortPayments from "./pages/SortPayments";
import StatementUpload from "./pages/StatementUpload";
import Demo from "./pages/Demo";
import PWAUpdatePrompt from "./PWAUpdatePrompt";
import PWAInstallPrompt from "./PWAInstallPrompt";
import AdminDashboard from "./pages/AdminDashboard";

function ProtectedRoute({ children }) {
  const token = sessionStorage.getItem("financeai_access_token");
  return token ? children : <Navigate to="/login" replace />;
}

function FinancePage({ view }) {
  return (
    <ProtectedRoute>
      <DashboardLayout>
        <Dashboard view={view} />
      </DashboardLayout>
    </ProtectedRoute>
  );
}

function App() {
  return (
    <BrowserRouter>
      <PWAUpdatePrompt />
      <PWAInstallPrompt />

      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/demo" element={<Demo />} />
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="/forgot-password" element={<ForgotPassword />} />
        <Route path="/reset-password" element={<ResetPassword />} />

        <Route path="/dashboard" element={<FinancePage view="dashboard" />} />
        <Route path="/expenses" element={<FinancePage view="expenses" />} />
        <Route path="/budgets" element={<FinancePage view="budgets" />} />
        <Route path="/insights" element={<FinancePage view="insights" />} />

        <Route
          path="/admin"
          element={
            <ProtectedRoute>
              <DashboardLayout>
                <AdminDashboard />
              </DashboardLayout>
            </ProtectedRoute>
          }
        />

        <Route
          path="/alerts"
          element={
            <ProtectedRoute>
              <DashboardLayout>
                <BankAlerts />
              </DashboardLayout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/sort"
          element={
            <ProtectedRoute>
              <DashboardLayout>
                <SortPayments />
              </DashboardLayout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/statement"
          element={
            <ProtectedRoute>
              <DashboardLayout>
                <StatementUpload />
              </DashboardLayout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/profile"
          element={
            <ProtectedRoute>
              <DashboardLayout>
                <Profile />
              </DashboardLayout>
            </ProtectedRoute>
          }
        />
        <Route
          path="/settings"
          element={
            <ProtectedRoute>
              <DashboardLayout>
                <Settings />
              </DashboardLayout>
            </ProtectedRoute>
          }
        />

        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Routes>
    </BrowserRouter>
  );
}

export default App;
