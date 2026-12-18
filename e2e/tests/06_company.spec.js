// Part D – a company publishes a trip, a customer books it, the company cancels it (full refund + notification).
const { test, expect } = require("@playwright/test");
const { resetDb, day, at, login, logout, completeBooking, apiGet } = require("../helpers");

test.beforeAll(resetDb);

test("trip life cycle: create, book, cancel", async ({ page }) => {
  await login(page, "ops@railexpress.com");
  await page.goto("/company/trips/new");
  await page.getByLabel("Trip code").fill("RX-201");
  const selects = page.locator("form select");
  await selects.nth(0).selectOption({ label: "Ankara - Istanbul (YHT)" });
  await selects.nth(1).selectOption({ label: "Siemens Velaro TR – Train YHT-01" });
  await selects.nth(2).selectOption({ label: "Rail flexible" });
  // overlapping RX-111 (+11 days 09:00-13:15) -> VEHICLE_BUSY
  await page.getByLabel("Departure").fill(at(11, 10));
  await page.getByLabel("Arrival").fill(at(11, 14));
  const prices = page.locator('input[step="0.01"]');
  await prices.nth(0).fill("500");
  await prices.nth(1).fill("950");
  await page.getByRole("button", { name: "Create trip" }).click();
  await expect(page.locator(".banner-error")).toContainText("already runs another trip");
  await page.getByLabel("Departure").fill(at(20, 9));
  await page.getByLabel("Arrival").fill(at(20, 13, 15));
  await page.getByRole("button", { name: "Create trip" }).click();
  await expect(page.getByText("The trip has been created")).toBeVisible();
  const tripId = Number(page.url().match(/trips\/(\d+)/)[1]);
  await logout(page);

  // the customer finds and books it
  await login(page, "jane@example.com");
  await page.goto(`/search?origin_city=Ankara&destination_city=Istanbul&date=${day(20)}`);
  await page.locator("tr", { hasText: "RX-201" }).getByRole("link", { name: "Book" }).click();
  const bookingId = await completeBooking(page);
  await logout(page);

  // the company sees the passenger and cancels the trip
  await login(page, "ops@railexpress.com");
  await page.goto(`/company/trips/${tripId}`);
  await expect(page.locator("table").last()).toContainText("jane@example.com");
  await page.getByRole("button", { name: "Cancel trip" }).click();
  await page.locator(".modal textarea").fill("Line maintenance");
  await page.locator(".modal").getByRole("button", { name: "Cancel trip" }).click();
  await expect(page.getByText(/1 ticket\(s\) were refunded in full \(500,00 TRY\)/)).toBeVisible();
  await logout(page);

  // trg_after_trip_cancellation refunded and notified the customer
  await login(page, "jane@example.com");
  const b = await apiGet(page, `/bookings/${bookingId}`);
  expect(b.booking_status).toBe("cancelled");
  expect(b.payments.filter((p) => p.payment_type === "refund").map((p) => p.amount)).toEqual([500]);
  await page.goto("/notifications");
  await expect(page.locator(".a-notif").first()).toContainText("Line maintenance");
});
