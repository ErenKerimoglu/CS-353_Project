// Parts B + C – search with filters, trip details, booking with a discount, seats taken afterwards.
const { test, expect } = require("@playwright/test");
const { resetDb, day, login, completeBooking, apiGet } = require("../helpers");

test.beforeAll(resetDb);

test("search, filter and sort one-way trips", async ({ page }) => {
  await page.goto(`/search?origin_city=Ankara&destination_city=Istanbul&date=${day(10)}`);
  await expect(page.locator("table")).toContainText("AB-101");
  await expect(page.locator("table")).toContainText("SK-301");
  await page.goto(`/search?origin_city=Ankara&destination_city=Istanbul&date=${day(10)}&transport_type=bus`);
  await expect(page.locator("table")).toContainText("AB-101");
  await expect(page.locator("table")).not.toContainText("SK-301");
});

test("customer books two seats with a discount code", async ({ page }) => {
  await login(page, "jane@example.com");
  await page.goto(`/search?origin_city=Ankara&destination_city=Istanbul&date=${day(10)}&passengers=2`);
  await page.locator("tr", { hasText: "AB-101" }).getByRole("link", { name: "Details" }).click();
  await expect(page.getByText("Ankara AŞTİ").first()).toBeVisible();
  await page.getByRole("link", { name: "Book this class" }).click();
  const id = await completeBooking(page, {
    passengers: [{ first: "Jane", last: "Doe", birth: "1998-03-14" }, { first: "Ali", last: "Doe", birth: "2015-06-01" }],
    code: "STUDENT10",
  });
  const b = await apiGet(page, `/bookings/${id}`);
  expect(b.total_price).toBe(1170);                                         // 2 × 650 − 10 %
  expect(b.tickets.map((t) => t.ticket_status)).toEqual(["confirmed", "confirmed"]);
  const seats = await apiGet(page, "/trips/1/seats");
  expect(seats.items.filter((s) => s.is_taken)).toHaveLength(2);
  await expect(page.locator(".bell .count")).toHaveText("1");               // "Booking confirmed"
});
