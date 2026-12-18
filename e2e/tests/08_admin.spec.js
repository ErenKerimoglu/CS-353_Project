// Part A – administrator: dashboard, suspending a user, review moderation.
const { test, expect } = require("@playwright/test");
const { resetDb, login, logout } = require("../helpers");

test.beforeAll(resetDb);

test("suspend and reactivate a customer", async ({ page }) => {
  await login(page, "admin@mttbms.com");
  await expect(page.getByText("Most popular routes")).toBeVisible();
  await page.goto("/admin/users");
  await page.getByLabel("Search by name or e-mail").fill("zeynep");
  await page.getByRole("button", { name: "Search" }).click();
  await page.locator("tr", { hasText: "zeynep@example.com" }).getByRole("button", { name: "Suspend" }).click();
  await page.locator(".modal").getByRole("button", { name: "Suspend" }).click();
  await expect(page.getByText("Zeynep Acar has been suspended.")).toBeVisible();
  await logout(page);

  await page.goto("/login");
  await page.fill("input[type=email]", "zeynep@example.com");
  await page.fill("input[type=password]", "Demo1234!");
  await page.click("button[type=submit]");
  await expect(page.locator(".banner-error")).toContainText("suspended");

  await login(page, "admin@mttbms.com");
  await page.goto("/admin/users");
  await page.getByLabel("Search by name or e-mail").fill("zeynep");
  await page.getByRole("button", { name: "Search" }).click();
  await page.locator("tr", { hasText: "zeynep@example.com" }).getByRole("button", { name: "Reactivate" }).click();
  await page.locator(".modal").getByRole("button", { name: "Reactivate" }).click();
  await logout(page);
  await login(page, "zeynep@example.com");
});

test("hide a review", async ({ page }) => {
  await login(page, "admin@mttbms.com");
  await page.goto("/admin/reviews");
  const first = page.locator("tbody tr").first();
  const comment = (await first.locator(".a-review span").nth(1).innerText()).trim();
  await first.getByRole("button", { name: "Hide" }).click();
  await page.locator(".a-tabs").getByText("Hidden").click();
  await expect(page.locator("tbody")).toContainText(comment);
});
