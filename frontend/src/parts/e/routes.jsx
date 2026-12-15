// Part E – loyalty program pages. RedeemPoints.jsx is embedded by Part C's payment step.
import { RequireRole } from "../../auth/AuthContext";
import CompanyLoyaltyPage from "./CompanyLoyaltyPage";
import LoyaltyPage from "./LoyaltyPage";
import MembershipPage from "./MembershipPage";

export const routes = [
  { path: "/loyalty", element: <RequireRole role="customer"><LoyaltyPage /></RequireRole> },
  { path: "/loyalty/:membershipNo", element: <RequireRole role="customer"><MembershipPage /></RequireRole> },
  { path: "/company/loyalty", element: <RequireRole role="company"><CompanyLoyaltyPage /></RequireRole> },
];

export const navItems = [
  { role: "customer", label: "Loyalty", to: "/loyalty" },
  { role: "company", label: "Loyalty", to: "/company/loyalty" },
];
