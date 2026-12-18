// Part E – join a program, earn points with a booking, redeem them on the next booking.
const { test, expect } = require("@playwright/test");
const { resetDb, login, completeBooking, apiGet } = require("../helpers");

test.beforeAll(resetDb);

test("earn and redeem loyalty points", async ({ page }) => {
  await login(page, "ali@example.com");
  await page.goto("/loyalty");
  await page.locator(".card, div", { hasText: "Anadolu Club" }).getByRole("button", { name: "Join" }).first().click();
  await expect.poll(async () => (await apiGet(page, "/loyalty/memberships")).items.length).toBe(1);

  await page.goto("/book?type=one_way&trips=1&class=economy&passengers=1");
  await completeBooking(page);
  const m = (await apiGet(page, "/loyalty/memberships")).items[0];
  expect(m.points_balance).toBe(325);                                      // 650 TRY × 0.5 points per TRY

  await page.goto("/book?type=one_way&trips=2&class=economy&passengers=1");
  const id = await completeBooking(page, { redeemPoints: 100 });          // 100 points × 0.10 = 10 TRY
  const b = await apiGet(page, `/bookings/${id}`);
  const methods = b.payments.map((p) => [p.payment_method, p.amount]);
  expect(methods).toContainEqual(["points", 10]);
  expect(methods).toContainEqual(["credit_card", 640]);
  const after = (await apiGet(page, "/loyalty/memberships")).items[0];
  expect(after.points_balance).toBe(325 - 100 + 325);
});
