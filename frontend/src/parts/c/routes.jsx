// Part C – booking, waiting list, reservations, cancellation. All pages are for customers only.
import { RequireRole } from "../../auth/AuthContext";
import BookingDetailPage from "./BookingDetailPage";
import BookPage from "./BookPage";
import BookingsPage from "./BookingsPage";
import WaitlistPage from "./WaitlistPage";

const customer = (page) => <RequireRole role="customer">{page}</RequireRole>;

export const routes = [
  { path: "/book", element: customer(<BookPage />) },
  { path: "/bookings", element: customer(<BookingsPage />) },
  { path: "/bookings/:id", element: customer(<BookingDetailPage />) },
  { path: "/waitlist", element: customer(<WaitlistPage />) },
];

export const navItems = [
  { role: "customer", label: "My reservations", to: "/bookings" },
  { role: "customer", label: "Waiting list", to: "/waitlist" },
];
