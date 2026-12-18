// End-to-end tests: the real React app, Flask API and PostgreSQL database together.
// `npm test` starts the back end and the front end if they are not running yet (see README.md).
const { defineConfig } = require("@playwright/test");

const PY = process.env.PYTHON || (process.platform === "win32" ? "python" : "python3");

module.exports = defineConfig({
  testDir: "./tests",
  fullyParallel: false,
  workers: 1,                       // all tests share one database
  timeout: 60_000,
  expect: { timeout: 10_000 },
  reporter: [["list"], ["html", { open: "never" }]],
  use: {
    baseURL: process.env.BASE_URL || "http://localhost:5173",
    viewport: { width: 1280, height: 860 },
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
  },
  webServer: [
    { command: `${PY} run.py`, cwd: "../backend", url: "http://127.0.0.1:5000/api/health", reuseExistingServer: true, timeout: 60_000 },
    { command: "npm run dev -- --port 5173 --strictPort", cwd: "../frontend", url: "http://localhost:5173", reuseExistingServer: true, timeout: 60_000 },
  ],
});
