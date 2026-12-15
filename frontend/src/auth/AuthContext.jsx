// Authentication state (Part A).
//
//   const { user, loading, login, logout, refresh } = useAuth();
//   user = { user_id, role: "customer" | "company" | "admin", email, display_name }  or null
//
//   <RequireRole role="customer"> ... </RequireRole>            one role
//   <RequireRole role={["company", "admin"]}> ... </RequireRole> several roles
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { api } from "../api/client";
import Spinner from "../components/Spinner";
import Page from "../components/Page";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    try {
      setUser(await api.get("/auth/me"));
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const login = async (email, password) => {
    const u = await api.post("/auth/login", { email, password });
    setUser(u);
    return u;
  };

  const logout = async () => {
    try {
      await api.post("/auth/logout");
    } finally {
      setUser(null);
    }
  };

  return <AuthContext.Provider value={{ user, loading, login, logout, refresh }}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}

export function homePathFor(user) {
  if (!user) return "/login";
  return { customer: "/search", company: "/company", admin: "/admin" }[user.role] ?? "/";
}

export function RequireRole({ role, children }) {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) return <Spinner />;
  if (!user) {
    const next = encodeURIComponent(location.pathname + location.search);
    return <Navigate to={`/login?next=${next}`} replace />;
  }
  const roles = Array.isArray(role) ? role : [role];
  if (!roles.includes(user.role)) {
    return (
      <Page title="Not allowed">
        <p>This page is not available for your account type.</p>
      </Page>
    );
  }
  return children;
}
