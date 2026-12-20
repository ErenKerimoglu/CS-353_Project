// Part E – the loyalty pages of the customer and the company (07_loyalty covers earning through bookings).
// `SCREENSHOTS=1 npx playwright test 09` also saves the images of the user manual (docs/final/screenshots/e/).
const fs = require("fs");
const path = require("path");
const { test, expect } = require("@playwright/test");
const { resetDb, login, logout, apiGet } = require("../helpers");

const DIR = path.join(__dirname, "..", "..", "docs", "final", "screenshots", "e");

/** Save a screenshot of the page, or of one element, if SCREENSHOTS=1. */
async function shot(page, name, element = null) {
  if (!process.env.SCREENSHOTS) return;
  fs.mkdirSync(DIR, { recursive: true });
  const file = path.join(DIR, `${name}.png`);
  if (element) await element.screenshot({ path: file });
  else await page.screenshot({ path: file, fullPage: true });
}

test.use({ deviceScaleFactor: 2, viewport: { width: 1180, height: 600 } });
test.beforeEach(resetDb);

test("customer: join, follow points, pay with points", async ({ page }) => {
  // Ali has no membership: both programs can be joined
  await login(page, "ali@example.com");
  await page.goto("/loyalty");
  await expect(page.getByText("You are not a member of any loyalty program yet")).toBeVisible();
  await shot(page, "01_join_a_program");
  await page.locator('[data-testid^="program-"]', { hasText: "Anadolu Club" }).getByRole("button", { name: "Join" }).click();
  await expect(page.getByText("You joined Anadolu Club. You start at the Bronze tier.")).toBeVisible();
  await expect(page.locator('[data-testid^="membership-"]')).toContainText("1.000 points to Silver");
  await shot(page, "02_joined");
  await logout(page);

  // Jane is Silver with 670 points
  await login(page, "jane@example.com");
  await page.goto("/loyalty");
  const club = page.locator('[data-testid^="membership-"]', { hasText: "Anadolu Club" });
  await expect(club).toContainText("670 points");
  await expect(club).toContainText("Highest tier reached");
  await shot(page, "03_my_memberships");
  await club.getByRole("link", { name: /Point history/ }).click();
  await expect(page.getByRole("heading", { name: /Anadolu Club — membership #/ })).toBeVisible();
  await expect(page.locator("tbody tr")).toHaveCount(4);
  await shot(page, "04_point_history");

  // payment step: more than the balance cannot be applied, 500 points are worth 50 TRY
  await page.goto("/book?type=one_way&trips=1&class=economy&passengers=1");
  for (let step = 0; step < 3; step++) await page.getByRole("button", { name: "Continue" }).click();
  const box = page.getByTestId("redeem-points");
  await box.getByLabel("Points to redeem").fill("671");
  await expect(box.getByText("Enter a whole number between 1 and 670.")).toBeVisible();
  await expect(box.getByRole("button", { name: "Apply" })).toBeDisabled();
  await shot(page, "05_too_many_points", box);
  await box.getByLabel("Points to redeem").fill("500");
  await box.getByRole("button", { name: "Apply" }).click();
  await expect(box.getByText("500 points applied: −50,00 TRY")).toBeVisible();
  await shot(page, "06_pay_with_points");
  await page.getByLabel("Card holder").fill("Jane Doe");
  await page.getByLabel("Card number").fill("4111111111111111");
  await page.getByLabel("Expiry (MM/YY)").fill("12/30");
  await page.getByLabel("CVC").fill("123");
  await page.getByRole("button", { name: /Confirm and pay/ }).click();
  await page.waitForURL(/\/bookings\/\d+\?new=1/);

  // 670 - 500 + floor(650 × 0.5 × 1.2) = 560
  const m = (await apiGet(page, "/loyalty/memberships")).items.find((x) => x.program_name === "Anadolu Club");
  expect([m.points_balance, m.lifetime_points]).toEqual([560, 1560]);
});

test("company: create a program, manage perks and tiers, deactivate", async ({ page }) => {
  await login(page, "ops@anadolubus.com");
  await page.goto("/company/loyalty");
  const club = page.locator('[data-testid^="company-program-"]', { hasText: "Anadolu Club" });
  await expect(club).toContainText("Active");
  await club.getByRole("button", { name: "Members (1)" }).click();
  await expect(page.getByRole("heading", { name: "Members of Anadolu Club" })).toBeVisible();
  await expect(page.getByRole("cell", { name: "Jane Doe" })).toBeVisible();
  await shot(page, "07_company_program_members");

  // new program: the tier rules are checked by the server
  const form = page.locator("form.card");
  await form.getByLabel("Program name").fill("Anadolu Plus");
  const tier = async (n, name, points, multiplier, perks = "") => {
    await form.getByLabel(`tier ${n} name`).fill(name);
    await form.getByLabel(`tier ${n} min points`).fill(points);
    await form.getByLabel(`tier ${n} multiplier`).fill(multiplier);
    await form.getByLabel(`tier ${n} perks`).fill(perks);
  };
  await form.getByRole("button", { name: "+ Add tier" }).click();
  await form.getByRole("button", { name: "+ Add tier" }).click();
  await tier(2, "Silver", "1500", "1.25", "Priority boarding");
  await tier(3, "Gold", "4000", "1.1", "Free seat selection, Extra baggage");
  await form.getByRole("button", { name: "Save program" }).click();
  await expect(form.getByRole("alert")).toContainText("The multiplier of 'Gold' cannot be lower than that of 'Silver'");
  await shot(page, "08_new_program_error", form);
  await tier(3, "Gold", "4000", "1.5", "Free seat selection, Extra baggage");
  await form.getByRole("button", { name: "Save program" }).click();
  await expect(page.getByText('Program "Anadolu Plus" created.')).toBeVisible();

  const plus = page.locator('[data-testid^="company-program-"]', { hasText: "Anadolu Plus" });
  await plus.getByLabel("new perk for Bronze").fill("Free tea");
  await plus.getByRole("button", { name: "Add", exact: true }).first().click();
  await expect(plus.getByText("Free tea")).toBeVisible();
  await shot(page, "09_program_created", plus);
  await plus.getByRole("button", { name: "remove Free tea" }).click();
  await expect(plus.getByText("Free tea")).toHaveCount(0);

  // a new tier below Jane's 1170 lifetime points moves her up at once
  await club.getByPlaceholder("Name").fill("Gold");
  await club.getByPlaceholder("Min. lifetime points").fill("1100");
  await club.getByPlaceholder("Multiplier").fill("1.5");
  await club.getByRole("button", { name: "Add tier" }).click();
  await expect(page.locator("tr", { hasText: "Anadolu Club" }).filter({ hasText: "Gold" })).toBeVisible();

  await club.getByRole("button", { name: "Deactivate" }).click();
  await expect(club).toContainText("Inactive");
  await shot(page, "10_program_inactive", club);
  await logout(page);

  // members of an inactive program keep their card, other customers cannot join
  await login(page, "jane@example.com");
  await page.goto("/loyalty");
  const card = page.locator('[data-testid^="membership-"]', { hasText: "Anadolu Club" });
  await expect(card).toContainText("Program paused");
  await shot(page, "11_program_paused", card);
  await logout(page);
  await login(page, "ali@example.com");
  await page.goto("/loyalty");
  await expect(page.locator('[data-testid^="program-"]', { hasText: "SkyMiles" })).toBeVisible();
  await expect(page.locator('[data-testid^="program-"]', { hasText: "Anadolu Club" })).toHaveCount(0);
});
