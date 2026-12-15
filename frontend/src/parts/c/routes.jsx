// Part C – booking, waiting list, reservations, cancellation. All pages are for customers only.
import { RequireRole } from "../../auth/AuthContext";
import BookingDetailPage from "./BookingDetailPage";
import BookingsPage from "./BookingsPage";

const customer = (page) => <RequireRole role="customer">{page}</RequireRole>;

export const routes = [
  { path: "/bookings", element: customer(<BookingsPage />) },
  { path: "/bookings/:id", element: customer(<BookingDetailPage />) },
];

export const navItems = [
  { role: "customer", label: "My reservations", to: "/bookings" },
];
