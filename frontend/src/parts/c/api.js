// Part C – every API call of the booking pages in one place (paths and shapes: PART_C §C2).
//
//   import { cApi } from "./api";
//   const b = await cApi.createBooking(body);        // -> {booking_id, pnr_code, ...}
//
// Trip data comes from Part B's endpoints. Until Part B is merged those routes do not exist; then the
// seed trips are served from fixtures.js (same shapes as Part B §2), so the pages work either way.
import { api } from "../../api/client";
import { fixtureFares, fixtureSeats, fixtureTrip } from "./fixtures";

// Use the fixture only when the real endpoint answered 404 and a fixture exists for that trip.
async function withFixture(request, fixture) {
  try {
    return await request();
  } catch (err) {
    const fallback = err?.status === 404 ? fixture() : null;
    if (fallback) return fallback;
    throw err;
  }
}

export const cApi = {
  // ---- Part B (trip data) -------------------------------------------------------------
  trip: (id) => withFixture(() => api.get(`/trips/${id}`), () => fixtureTrip(id)),
  fares: (id) => withFixture(() => api.get(`/trips/${id}/fares`), () => fixtureFares(id)),
  seats: (id) => withFixture(() => api.get(`/trips/${id}/seats`), () => fixtureSeats(id)),

  // ---- booking ------------------------------------------------------------------------
  quote: (body) => api.post("/bookings/quote", body),
  createBooking: (body) => api.post("/bookings", body),

  // ---- my reservations ----------------------------------------------------------------
  bookings: (period) => api.get("/bookings", { period }),
  booking: (id) => api.get(`/bookings/${id}`),
  refundPreview: (id) => api.get(`/bookings/${id}/refund-preview`),
  cancelBooking: (id, reason) => api.post(`/bookings/${id}/cancel`, { reason }),

  // ---- waiting list -------------------------------------------------------------------
  joinWaitlist: (tripId, fareClass, requestedSeats) =>
    api.post("/waitlist", { trip_id: tripId, fare_class: fareClass, requested_seats: requestedSeats }),
  waitlist: () => api.get("/waitlist"),
  offers: () => api.get("/waitlist/offers"),
  leaveWaitlist: (entryId) => api.post(`/waitlist/${entryId}/leave`),
};
