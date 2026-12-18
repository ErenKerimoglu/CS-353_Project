// Part C – full fare, waiting list, cancellation offers the seat to the first customer in the queue.
const { test, expect } = require("@playwright/test");
const { resetDb, login, logout, completeBooking, apiGet } = require("../helpers");

test.beforeAll(resetDb);

test("waiting list offer after a cancellation", async ({ page }) => {
  // Ali books all 4 seats of bus trip 1
  await login(page, "ali@example.com");
  await page.goto("/book?type=one_way&trips=1&class=economy&passengers=4");
  const aliBooking = await completeBooking(page);
  await logout(page);

  // Jane finds the fare full and joins the waiting list
  await login(page, "jane@example.com");
  await page.goto("/book?type=one_way&trips=1&class=economy&passengers=1");
  await expect(page.getByText(/Not enough seats/)).toBeVisible();
  await page.getByRole("button", { name: "Join the waiting list" }).click();
  await expect(page.getByText(/You are number/)).toContainText("1");
  await logout(page);

  // Ali cancels -> trg_after_cancellation offers the seat to Jane
  await login(page, "ali@example.com");
  await page.goto(`/bookings/${aliBooking}`);
  await page.getByRole("button", { name: "Cancel reservation" }).click();
  await expect(page.locator(".modal")).toContainText("Total refund");
  await page.locator(".modal").getByRole("button", { name: /Cancel/ }).last().click();
  await expect(page.getByText(/Refund of .* issued/)).toBeVisible();
  await logout(page);

  // Jane books the offered seat
  await login(page, "jane@example.com");
  await page.goto("/waitlist");
  await page.getByRole("button", { name: "Book now" }).click();
  await expect(page.getByText("You are booking a seat offered to you from the waiting list.")).toBeVisible();
  await completeBooking(page);
  const list = await apiGet(page, "/waitlist");
  expect(list.items[0].entry_status).toBe("booked");
});
