// Parts B + C – round trip and two-leg journeys booked as one reservation.
const { test, expect } = require("@playwright/test");
const { resetDb, day, login, completeBooking, apiGet } = require("../helpers");

test.beforeAll(resetDb);

test("round trip Ankara ⇄ Istanbul", async ({ page }) => {
  await login(page, "jane@example.com");
  await page.goto(`/search?type=round_trip&origin_city=Ankara&destination_city=Istanbul&date=${day(10)}&return_date=${day(14)}`);
  await page.locator("tr", { hasText: "AB-202" }).first().getByRole("link", { name: "Book" }).click();
  const id = await completeBooking(page);
  const b = await apiGet(page, `/bookings/${id}`);
  expect(b.trip_type).toBe("round_trip");
  expect(b.tickets.map((t) => t.segment_no)).toEqual([1, 2]);
});

test("two-leg journey Ankara → Istanbul → Izmir", async ({ page }) => {
  await login(page, "ali@example.com");
  await page.goto(`/search?type=two_leg&origin_city=Ankara&destination_city=Izmir&date=${day(10)}`);
  const row = page.locator("article.b-journey").filter({ hasText: "SK-301" }).filter({ hasText: "SK-401" });
  await row.getByRole("link", { name: "Book" }).click();
  const id = await completeBooking(page);
  const b = await apiGet(page, `/bookings/${id}`);
  expect(b.trip_type).toBe("two_leg");
  expect(b.tickets.map((t) => t.trip_code)).toEqual(["SK-301", "SK-401"]);
});
