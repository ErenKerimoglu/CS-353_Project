// Page frame: top navigation built from every part's `navItems` (src/parts/*/routes.jsx).
// A nav item is { role: "customer" | "company" | "admin" | "guest" | [..], label, to }.
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { allNavItems } from "../partsRegistry";

export default function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const role = user?.role ?? "guest";
  const items = allNavItems.filter((it) => (Array.isArray(it.role) ? it.role : [it.role]).includes(role));

  const onLogout = async () => {
    await logout();
    navigate("/login");
  };

  return (
    <div className="app">
      <header className="topbar">
        <NavLink to="/" className="brand">MTTBMS</NavLink>
        <nav className="nav">
          {items.map((it) => (
            <NavLink key={it.to} to={it.to} className={({ isActive }) => (isActive ? "active" : "")}>{it.label}</NavLink>
          ))}
        </nav>
        <div className="userbox">
          {user ? (
            <>
              <span className="username">{user.display_name}</span>
              <span className="role-badge">{user.role}</span>
              <button className="btn btn-link" onClick={onLogout}>Log out</button>
            </>
          ) : (
            <NavLink to="/login">Log in</NavLink>
          )}
        </div>
      </header>
      <main className="content">
        <Outlet />
      </main>
    </div>
  );
}
