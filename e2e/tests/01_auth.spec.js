// Part A – registration, login, company approval.
const { test, expect } = require("@playwright/test");
const { resetDb, login, logout } = require("../helpers");

test.beforeAll(resetDb);

test("customer registers, logs out and logs in again", async ({ page }) => {
  await page.goto("/register");
  await page.getByLabel("First name").fill("Ece");
  await page.getByLabel("Last name").fill("Yilmaz");
  await page.getByLabel("Date of birth").fill("2000-05-05");
  await page.locator("input[type=tel]").fill("+905551112233");
  await page.getByLabel("E-mail").fill("jane@example.com");
  await page.locator("input[type=tel]").click();                              // leave the e-mail field
  await expect(page.getByText("An account with this e-mail already exists.")).toBeVisible();
  await page.getByLabel("E-mail").fill("ece.e2e@example.com");
  await page.locator('input[autocomplete="new-password"]').nth(0).fill("Secret123");
  await page.locator('input[autocomplete="new-password"]').nth(1).fill("Secret123");
  await page.getByRole("button", { name: "Create account" }).click();
  await page.waitForURL("**/search");
  await expect(page.locator(".userbox")).toContainText("Ece Yilmaz");
  await logout(page);
  await login(page, "ece.e2e@example.com", "Secret123");
});

test("wrong password is refused", async ({ page }) => {
  await page.goto("/login");
  await page.fill("input[type=email]", "jane@example.com");
  await page.fill("input[type=password]", "nope");
  await page.click("button[type=submit]");
  await expect(page.locator(".banner-error")).toHaveText("E-mail or password is wrong.");
});

test("company registers, waits for approval, is approved and logs in", async ({ page }) => {
  await page.goto("/register/company");
  await page.getByLabel("Company name").fill("Karadeniz Tur");
  await page.getByLabel("Tax number").fill("5555555555");
  await page.getByLabel("City").fill("Trabzon");
  await page.getByLabel("Business e-mail").fill("info@karadeniz-e2e.com");
  await page.locator('input[autocomplete="new-password"]').nth(0).fill("Company123");
  await page.locator('input[autocomplete="new-password"]').nth(1).fill("Company123");
  await page.getByRole("button", { name: "Submit for approval" }).click();
  await expect(page.getByText("Registration received")).toBeVisible();

  await page.goto("/login");
  await page.fill("input[type=email]", "info@karadeniz-e2e.com");
  await page.fill("input[type=password]", "Company123");
  await page.click("button[type=submit]");
  await expect(page.locator(".banner-error")).toContainText("waiting for administrator approval");

  await login(page, "admin@mttbms.com");
  await page.goto("/admin/companies");
  await page.locator("tr", { hasText: "Karadeniz Tur" }).getByRole("button", { name: "Approve" }).click();
  await page.locator(".modal").getByRole("button", { name: "Approve" }).click();
  await expect(page.getByText("Karadeniz Tur has been approved.")).toBeVisible();
  await logout(page);

  await login(page, "info@karadeniz-e2e.com", "Company123");
  await page.waitForURL("**/company");
  await expect(page.locator(".bell .count")).toHaveText("1");                  // "Company approved"
});
