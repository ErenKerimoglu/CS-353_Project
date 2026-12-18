// Shared steps of the end-to-end tests.
const { execFileSync } = require("child_process");
const path = require("path");
const { expect } = require("@playwright/test");

const PY = process.env.PYTHON || (process.platform === "win32" ? "python" : "python3");
const PASSWORD = "Demo1234!";

/** Re-create the database from db/*.sql (every spec file starts from the same sample data). */
function resetDb() {
  execFileSync(PY, ["reset_db.py"], { cwd: path.join(__dirname, "..", "backend"), stdio: "pipe" });
}

/** Local date `days` from today as YYYY-MM-DD / YYYY-MM-DDTHH:MM (the seed data is relative to today). */
const pad = (n) => String(n).padStart(2, "0");
function day(days) {
  const d = new Date();
  d.setDate(d.getDate() + days);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}
const at = (days, h, m = 0) => `${day(days)}T${pad(h)}:${pad(m)}`;

async function login(page, email, password = PASSWORD) {
  await page.goto("/login");
  await page.fill("input[type=email]", email);
  await page.fill("input[type=password]", password);
  await page.click("button[type=submit]");
  await expect(page.locator(".userbox")).toContainText("Log out");
}

async function logout(page) {
  await page.click("text=Log out");
  await page.waitForURL("**/login");
}

/** Run the four steps of Part C's /book page that is open now. passengers: [{first, last, birth}] */
async function completeBooking(page, { passengers = [], code = null, redeemPoints = null } = {}) {
  await expect(page.locator(".c-steps")).toBeVisible();
  await page.getByRole("button", { name: "Continue" }).click();                          // 1. trip
  const cards = await page.getByLabel("First name").count();                             // 2. passengers
  for (let i = 0; i < cards; i++) {
    // given passengers, otherwise keep the pre-filled values (passenger 1 = the customer) or invent one
    const given = passengers[i];
    const fill = async (label, value) => {
      const box = page.getByLabel(label).nth(i);
      if (given || !(await box.inputValue())) await box.fill(value);
    };
    await fill("First name", given?.first ?? "Passenger");
    await fill("Last name", given?.last ?? String(i + 1));
    await fill("Birth date", given?.birth ?? "1990-01-01");
  }
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: "Continue" }).click();                          // 3. seats (automatic)
  if (code) {                                                                            // 4. payment
    await page.getByPlaceholder("e.g. STUDENT10").fill(code);
    await page.getByRole("button", { name: "Apply" }).first().click();
    await expect(page.getByText(`${code} applied`)).toBeVisible();
  }
  if (redeemPoints) {
    await page.getByLabel("Points to redeem").fill(String(redeemPoints));
    await page.getByRole("button", { name: "Apply" }).last().click();
  }
  const card = page.getByLabel("Card number");
  if (await card.count()) {
    await page.getByLabel("Card holder").fill("Test Holder");
    await card.fill("4111111111111111");
    await page.getByLabel("Expiry (MM/YY)").fill("12/30");
    await page.getByLabel("CVC").fill("123");
  }
  await page.getByRole("button", { name: /Confirm and pay/ }).click();
  await page.waitForURL(/\/bookings\/\d+\?new=1/);
  await expect(page.getByText(/Booking [A-Z0-9]{6} confirmed/)).toBeVisible();
  return Number(page.url().match(/bookings\/(\d+)/)[1]);
}

/** JSON from the API with the browser's session cookie. */
async function apiGet(page, p) {
  const r = await page.request.get(`/api${p}`);
  expect(r.ok()).toBeTruthy();
  return r.json();
}

module.exports = { resetDb, day, at, login, logout, completeBooking, apiGet, PASSWORD };
