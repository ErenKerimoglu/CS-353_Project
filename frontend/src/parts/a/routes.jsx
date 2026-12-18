// Part A pages: sign in / registration, account, notifications, administrator.
import { RequireRole } from "../../auth/AuthContext";
import AccountPage from "./AccountPage";
import AdminCompanies from "./admin/AdminCompanies";
import AdminDashboard from "./admin/AdminDashboard";
import AdminReviews from "./admin/AdminReviews";
import AdminUsers from "./admin/AdminUsers";
import LoginPage from "./LoginPage";
import NotificationsPage from "./NotificationsPage";
import RegisterCompanyPage from "./RegisterCompanyPage";
import RegisterCustomerPage from "./RegisterCustomerPage";

const ALL = ["customer", "company", "admin"];
const admin = (page) => <RequireRole role="admin">{page}</RequireRole>;

export const routes = [
  { path: "/login", element: <LoginPage /> },
  { path: "/register", element: <RegisterCustomerPage /> },
  { path: "/register/company", element: <RegisterCompanyPage /> },
  { path: "/account", element: <RequireRole role={ALL}><AccountPage /></RequireRole> },
  { path: "/notifications", element: <RequireRole role={ALL}><NotificationsPage /></RequireRole> },
  { path: "/admin", element: admin(<AdminDashboard />) },
  { path: "/admin/companies", element: admin(<AdminCompanies />) },
  { path: "/admin/users", element: admin(<AdminUsers />) },
  { path: "/admin/reviews", element: admin(<AdminReviews />) },
];

export const navItems = [
  { role: "admin", label: "Dashboard", to: "/admin", end: true },
  { role: "admin", label: "Companies", to: "/admin/companies" },
  { role: "admin", label: "Users", to: "/admin/users" },
  { role: "admin", label: "Reviews", to: "/admin/reviews" },
];
