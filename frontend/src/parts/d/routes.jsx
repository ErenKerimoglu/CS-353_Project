// Part D – company operations. All pages are for approved companies only.
import { RequireRole } from "../../auth/AuthContext";
import CompanyDashboard from "./CompanyDashboard";
import DiscountsPage from "./DiscountsPage";
import NewTripPage from "./NewTripPage";
import PoliciesPage from "./PoliciesPage";
import RoutesPage from "./RoutesPage";
import TripDetailPage from "./TripDetailPage";
import TripsPage from "./TripsPage";
import VehiclesPage from "./VehiclesPage";

const company = (page) => <RequireRole role="company">{page}</RequireRole>;

export const routes = [
  { path: "/company", element: company(<CompanyDashboard />) },
  { path: "/company/trips", element: company(<TripsPage />) },
  { path: "/company/trips/new", element: company(<NewTripPage />) },
  { path: "/company/trips/:id", element: company(<TripDetailPage />) },
  { path: "/company/routes", element: company(<RoutesPage />) },
  { path: "/company/vehicles", element: company(<VehiclesPage />) },
  { path: "/company/policies", element: company(<PoliciesPage />) },
  { path: "/company/discounts", element: company(<DiscountsPage />) },
];

export const navItems = [
  { role: "company", label: "Dashboard", to: "/company", end: true },
  { role: "company", label: "Trips", to: "/company/trips" },
  { role: "company", label: "Routes", to: "/company/routes" },
  { role: "company", label: "Vehicles", to: "/company/vehicles" },
  { role: "company", label: "Policies", to: "/company/policies" },
  { role: "company", label: "Discounts", to: "/company/discounts" },
];
