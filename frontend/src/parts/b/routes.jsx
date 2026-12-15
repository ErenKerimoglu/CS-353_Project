// Part B – search, trip details, reviews, price alerts.
import { RequireRole } from "../../auth/AuthContext";
import AlertsPage from "./AlertsPage";
import MyReviewsPage from "./MyReviewsPage";
import NewReviewPage from "./NewReviewPage";
import SearchPage from "./SearchPage";
import TripPage from "./TripPage";

const customer = (page) => <RequireRole role="customer">{page}</RequireRole>;

export const routes = [
  { path: "/search", element: <SearchPage /> },
  { path: "/trips/:tripId", element: <TripPage /> },
  { path: "/alerts", element: customer(<AlertsPage />) },
  { path: "/reviews", element: customer(<MyReviewsPage />) },
  { path: "/reviews/new", element: customer(<NewReviewPage />) },
];

export const navItems = [
  { role: ["guest", "customer"], label: "Search", to: "/search" },
  { role: "customer", label: "Price alerts", to: "/alerts" },
  { role: "customer", label: "My reviews", to: "/reviews" },
];
