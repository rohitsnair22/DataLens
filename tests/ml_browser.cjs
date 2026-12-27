const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { createRequire } = require("node:module");
const { chromium } = createRequire(
  path.join(__dirname, "../frontend/package.json"),
)("playwright-core");
const url = process.env.DATALENS_TEST_URL || "http://127.0.0.1:5173";
assert(["localhost", "127.0.0.1"].includes(new URL(url).hostname));
(async () => {
  const browser = await chromium.launch({
    executablePath:
      process.env.DATALENS_BROWSER ||
      "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    headless: true,
    args: ["--disable-background-networking"],
  });
  const page = await browser.newPage({
      viewport: { width: 1450, height: 970 },
    }),
    errors = [],
    external = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("request", (r) => {
    if (
      /^https?:/.test(r.url()) &&
      new URL(r.url()).origin !== new URL(url).origin
    )
      external.push(r.url());
  });
  page.setDefaultTimeout(25000);
  let id;
  const button = (s) => page.getByRole("button", { name: s, exact: true }),
    panel = () => page.getByLabel("ML workspace", { exact: true });
  try {
    const r = await page.request.post(url + "/api/datasets", {
      multipart: {
        file: {
          name: "ml_browser_fixture.csv",
          mimeType: "text/csv",
          buffer: fs.readFileSync(
            path.join(__dirname, "../data/samples/ml_houses.csv"),
          ),
        },
      },
    });
    assert.equal(r.status(), 201);
    id = (await r.json()).id;
    await page.goto(url);
    await page.getByLabel("Active dataset").selectOption(id);
    await button("Machine Learning").click();
    await panel().selectOption("Regression");
    await button("Continue").click();
    await button("Continue").click();
    await page.getByLabel("Target field").selectOption("sale_price");
    await button("Continue").click();
    await page.getByLabel("Numerical imputation").selectOption("median");
    await button("Continue").click();
    await page.getByRole("button", { name: /^Ridge/ }).click();
    await button("Continue").click();
    await page.getByLabel("Experiment name").fill("Browser regression");
    await button("Continue").click();
    await button("Train model").click();
    await page.getByText(/completed · Browser regression/).waitFor();
    await button("View evaluation").click();
    await page.getByRole("heading", { name: "Actual vs predicted" }).waitFor();
    await page.locator(".mlGraph .js-plotly-plot").first().waitFor();
    await button("Save model").click();
    const dialog = page.getByRole("dialog");
    await dialog.getByLabel("Model name").fill("Browser Ridge");
    await dialog
      .getByRole("button", { name: "Save model", exact: true })
      .click();
    await panel().selectOption("Saved Models");
    await button("Load model").click();
    await page.getByLabel(/^area_sqft/).fill("1800");
    await page.getByLabel(/^age_years/).fill("8");
    await page.getByLabel(/^district/).fill("West");
    await button("Predict").click();
    await page.locator(".mlResult h2").waitFor();
    assert(Number(await page.locator(".mlResult h2").textContent()) > 0);
    await button("Batch").click();
    await page
      .getByLabel(/Batch file/)
      .setInputFiles({
        name: "batch.csv",
        mimeType: "text/csv",
        buffer: Buffer.from("size,age_years,district\n1800,8,West\n"),
      });
    await page.getByLabel("area_sqft", { exact: true }).selectOption("size");
    await button("Preview predictions").click();
    await page.getByText("1 predictions · first 1 records").waitFor();
    const down = page.waitForEvent("download");
    await button("Download predictions").click();
    assert.match(
      fs.readFileSync(await (await down).path()).toString(),
      /prediction/,
    );
    await panel().selectOption("Model Comparison");
    await page.getByText(/compatible runs/).waitFor();
    await panel().selectOption("Experiment History");
    await button("Reuse settings").click();
    await page.getByLabel("Target field").waitFor();
    await button("Learning mode").click();
    await page.getByText("Learning guide", { exact: true }).waitFor();
    await page.setViewportSize({ width: 390, height: 844 });
    assert(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    assert.deepEqual(errors, []);
    assert.deepEqual(external, []);
    console.log(
      "ML wizard, background training, results, interactive figures, saving/loading, individual prediction, mapped batch export, comparison, history, learning mode and mobile layout passed. No external HTTP requests.",
    );
  } finally {
    if (id) await page.request.delete(url + "/api/datasets/" + id);
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
