// Part C – refund preview and cancellation; the seat becomes free again.
const { test, expect } = require("@playwright/test");
const { resetDb, login, completeBooking, apiGet } = require("../helpers");

test.beforeAll(resetDb);

test("cancel a flight booking with the policy refund", async ({ page }) => {
  await login(page, "jane@example.com");
  await page.goto("/book?type=one_way&trips=3&class=economy&passengers=1");
  const id = await completeBooking(page);
  expect((await apiGet(page, "/trips/3/seats")).items.filter((s) => s.is_taken)).toHaveLength(1);

  await page.getByRole("button", { name: "Cancel reservation" }).click();
  // Skyline's policy 10 days before departure: 80 % refund − 50 TRY fee = 1400 × 0.8 − 50 = 1070
  await expect(page.locator(".modal")).toContainText("1.070,00 TRY");
  await page.locator(".modal input").fill("Change of plans");
  await page.locator(".modal").getByRole("button", { name: /Cancel/ }).last().click();
  await expect(page.getByText("Refund of 1.070,00 TRY issued")).toBeVisible();

  const b = await apiGet(page, `/bookings/${id}`);
  expect(b.booking_status).toBe("cancelled");
  expect(b.payments.map((p) => p.payment_type)).toEqual(["charge", "refund"]);
  expect((await apiGet(page, "/trips/3/seats")).items.filter((s) => s.is_taken)).toHaveLength(0);
});
