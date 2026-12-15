// Part C – stand-in data for Part B's trip endpoints (shapes exactly as PART_B §B2).
// Mirrors trips 1–4 of db/seed.sql, with dates relative to today like the seed. Used by api.js only when
// GET /api/trips/:id[/fares|/seats] answers 404, i.e. before Part B is merged. Seat occupancy is not
// known here (all seats shown free); the database still rejects a taken seat with SEAT_TAKEN.

function at(daysFromToday, hhmm) {
  const d = new Date();
  d.setDate(d.getDate() + daysFromToday);
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${hhmm}:00`;
}

const busPolicy = {
  policy_name: "Flexible bus",
  policy_rules: [
    { min_hours_before: 24, refund_percentage: 100, cancellation_fee: 0 },
    { min_hours_before: 3, refund_percentage: 50, cancellation_fee: 10 },
  ],
};
const airPolicy = {
  policy_name: "Standard air",
  policy_rules: [
    { min_hours_before: 48, refund_percentage: 80, cancellation_fee: 50 },
    { min_hours_before: 6, refund_percentage: 30, cancellation_fee: 50 },
  ],
};
const bus = { company_id: 2, company_name: "Anadolu Bus", website: "anadolubus.com", vehicle_model: "Mercedes Travego",
  transport_type: "bus", amenities: ["wifi", "usb charger"], company_rating: 4.0, ...busPolicy };
const air = { company_id: 3, company_name: "Skyline Air", website: "skyline.com", vehicle_model: "Airbus A320neo",
  transport_type: "aircraft", amenities: ["wifi"], company_rating: null, ...airPolicy };

const TRIPS = {
  1: { ...bus, trip_code: "AB-101", departure_time: at(10, "08:00"), arrival_time: at(10, "13:30"), duration_min: 330,
       origin: "Ankara AŞTİ", destination: "Istanbul Esenler",
       schedule: [{ stop_order: 0, station_name: "Ankara AŞTİ", time: at(10, "08:00") },
                  { stop_order: 1, station_name: "Eskisehir Terminal", time: at(10, "10:30") },
                  { stop_order: 2, station_name: "Istanbul Esenler", time: at(10, "13:30") }] },
  2: { ...bus, trip_code: "AB-202", departure_time: at(14, "16:00"), arrival_time: at(14, "21:30"), duration_min: 330,
       origin: "Istanbul Esenler", destination: "Ankara AŞTİ",
       schedule: [{ stop_order: 0, station_name: "Istanbul Esenler", time: at(14, "16:00") },
                  { stop_order: 1, station_name: "Eskisehir Terminal", time: at(14, "19:30") },
                  { stop_order: 2, station_name: "Ankara AŞTİ", time: at(14, "21:30") }] },
  3: { ...air, trip_code: "SK-301", departure_time: at(10, "07:00"), arrival_time: at(10, "08:15"), duration_min: 75,
       origin: "Ankara Esenboga", destination: "Istanbul Airport",
       schedule: [{ stop_order: 0, station_name: "Ankara Esenboga", time: at(10, "07:00") },
                  { stop_order: 1, station_name: "Istanbul Airport", time: at(10, "08:15") }] },
  4: { ...air, trip_code: "SK-401", departure_time: at(10, "10:00"), arrival_time: at(10, "11:10"), duration_min: 70,
       origin: "Istanbul Airport", destination: "Izmir Adnan Menderes",
       schedule: [{ stop_order: 0, station_name: "Istanbul Airport", time: at(10, "10:00") },
                  { stop_order: 1, station_name: "Izmir Adnan Menderes", time: at(10, "11:10") }] },
};

const BUS_SEATS = [["1A", "window"], ["1B", "aisle"], ["2A", "window"], ["2B", "aisle"]]
  .map(([seat_no, seat_position]) => ({ seat_no, seat_class: "economy", seat_position, is_taken: false }));
const AIR_SEATS = [["1A", "business", "window"], ["1C", "business", "aisle"], ["10A", "economy", "window"],
  ["10B", "economy", "middle"], ["10C", "economy", "aisle"]]
  .map(([seat_no, seat_class, seat_position]) => ({ seat_no, seat_class, seat_position, is_taken: false }));

const FARES = {
  1: [{ fare_class: "economy", price: 650, baggage_allowance: 20, total_seats: 4, available_seats: 4 }],
  2: [{ fare_class: "economy", price: 650, baggage_allowance: 20, total_seats: 4, available_seats: 4 }],
  3: [{ fare_class: "economy", price: 1400, baggage_allowance: 15, total_seats: 3, available_seats: 3 },
      { fare_class: "business", price: 3200, baggage_allowance: 30, total_seats: 2, available_seats: 2 }],
  4: [{ fare_class: "economy", price: 1100, baggage_allowance: 15, total_seats: 3, available_seats: 3 },
      { fare_class: "business", price: 2600, baggage_allowance: 30, total_seats: 2, available_seats: 2 }],
};

export const fixtureTrip = (id) =>
  TRIPS[id] ? { trip_id: Number(id), trip_status: "scheduled", ...TRIPS[id], _fixture: true } : null;
export const fixtureFares = (id) => (FARES[id] ? { items: FARES[id], _fixture: true } : null);
export const fixtureSeats = (id) =>
  TRIPS[id] ? { items: TRIPS[id].transport_type === "bus" ? BUS_SEATS : AIR_SEATS, _fixture: true } : null;
