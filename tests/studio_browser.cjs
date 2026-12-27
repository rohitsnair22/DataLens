// Run against a local DataLens server. Only the fixture created here is deleted.
const assert = require("node:assert/strict");
const path = require("node:path");
const fs = require("node:fs");
const { createRequire } = require("node:module");
const { chromium } = createRequire(
  path.join(__dirname, "../frontend/package.json"),
)("playwright-core");
const url = process.env.DATALENS_TEST_URL || "http://127.0.0.1:5173";
assert(["localhost", "127.0.0.1"].includes(new URL(url).hostname));
const browserPath =
  process.env.DATALENS_BROWSER ||
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";

async function run() {
  const browser = await chromium.launch({
    headless: true,
    executablePath: browserPath,
    args: ["--disable-background-networking", "--enable-unsafe-swiftshader"],
  });
  const page = await browser.newPage({
      viewport: { width: 1440, height: 960 },
    }),
    errors = [],
    outside = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("request", (r) => {
    if (
      /^https?:/.test(r.url()) &&
      new URL(r.url()).origin !== new URL(url).origin
    )
      outside.push(r.url());
  });
  page.setDefaultTimeout(12000);
  let id;
  const button = (name) => page.getByRole("button", { name, exact: true });
  async function ready() {
    await page.waitForFunction(() => {
      const e = document.querySelector(".studioPlot .js-plotly-plot");
      return (
        e?._fullData?.length &&
        [...document.querySelectorAll("button")].some(
          (b) => b.textContent === "PNG" && !b.disabled,
        )
      );
    });
  }
  async function download(name) {
    const pending = page.waitForEvent("download");
    await button(name).click();
    return fs.readFileSync(await (await pending).path());
  }
  try {
    const data = [];
    for (let m = 0; m < 36; m++)
      for (let i = 0; i < 3; i++)
        for (let j = 0; j < 2; j++)
          data.push({
            x: i + 1,
            y: j + 1,
            z: (i + 1) * (j + 1),
            value: i + j + 1,
            category: ["Alpha", "Beta", "Gamma"][i],
            region: ["East", "West"][j],
            date: new Date(Date.UTC(2022, m, 1)).toISOString().slice(0, 10),
          });
    const res = await page.request.post(url + "/api/datasets", {
      multipart: {
        file: {
          name: "studio_verification.json",
          mimeType: "application/json",
          buffer: Buffer.from(JSON.stringify(data)),
        },
      },
    });
    assert.equal(res.status(), 201);
    id = (await res.json()).id;
    await page.goto(url);
    await page.getByLabel("Active dataset").selectOption(id);
    await button("Visualization").click();
    const charts = [
      "Bar",
      "Horizontal bar",
      "Grouped bar",
      "Stacked bar",
      "Line",
      "Area",
      "Stacked area",
      "Pie",
      "Donut",
      "Scatter",
      "Bubble",
      "Histogram",
      "Box",
      "Violin",
      "Heatmap",
      "Correlation",
      "Treemap",
      "Sunburst",
      "Funnel",
      "Waterfall",
      "Radar",
      "KPI",
      "Time series",
      "3D scatter",
      "Surface",
      "Missing values",
    ];
    for (const type of charts) {
      await page.getByLabel("Chart type", { exact: true }).selectOption(type);
      if (type === "Radar")
        await page
          .getByLabel("X axis", { exact: true })
          .selectOption("category");
      try {
        await ready();
      } catch (e) {
        throw Error(
          type +
            " failed to render: " +
            (await page.locator(".studioPlot").innerText()),
          { cause: e },
        );
      }
    }
    await page.getByLabel("Chart type", { exact: true }).selectOption("Bar");
    await page
      .getByLabel("Chart title", { exact: true })
      .fill("Value by region");
    await ready();
    const png = await download("PNG");
    assert.equal(png.subarray(1, 4).toString(), "PNG");
    assert.match((await download("SVG")).toString(), /<svg/);
    assert.match((await download("CSV")).toString(), /axis,value/);
    await button("Save chart").click();
    await page.getByText("Chart saved to this dataset.").waitFor();
    await button("Add to dashboard").click();
    await page.getByLabel("Dashboard name").fill("Browser verification");
    await button("Add chart").click();
    await page.getByText("Chart added.", { exact: false }).waitFor();
    await button("Dashboards").click();
    await page.getByLabel("Dashboard name").fill("Verified board");
    await button("Duplicate widget").click();
    assert.equal(await page.locator(".widget").count(), 2);
    await button("Edit").first().click();
    await page.getByLabel("Column span").selectOption("2");
    await page.getByLabel("Widget height").fill("280");
    await button("Apply widget").click();
    const original = await page
      .locator(".widget")
      .first()
      .getAttribute("style");
    await page.waitForFunction(
      () => document.querySelectorAll(".widget .js-plotly-plot").length === 2,
    );
    await button("Drag widget").first().dragTo(page.locator(".widget").last());
    await page.waitForFunction(
      (style) =>
        Array.from(document.querySelectorAll(".widget"))
          .at(-1)
          ?.getAttribute("style") === style,
      original,
    );
    assert.equal(
      await page.locator(".widget").last().getAttribute("style"),
      original,
    );
    await button("Add widget").click();
    await button("Text").click();
    await page.getByLabel("Widget text").fill("Reviewed local data");
    await button("Apply widget").click();
    await button("Add widget").click();
    await button("Table").click();
    await button("Apply widget").click();
    await page.getByText("Dashboard filters · 0").click();
    await button("Add filter").click();
    await page.getByLabel("Filter field").selectOption("region");
    await page.getByLabel("Match", { exact: true }).selectOption("One of");
    await page.getByLabel("Selected values").selectOption(["East"]);
    await page.getByText("108 rows ·", { exact: false }).waitFor();
    await button("Save changes").click();
    await page.getByText("Dashboard saved.", { exact: false }).waitFor();
    await button("Present").click();
    await button("Exit presentation").waitFor();
    assert.equal(await button("Edit").count(), 0);
    await page.getByLabel("Selected values").selectOption(["West"]);
    await page.waitForFunction(() =>
      document
        .querySelector(".boards.present table tbody")
        ?.textContent.includes("West"),
    );
    await page.getByLabel("Selected values").selectOption(["East"]);
    await button("Exit presentation").click();
    const config = JSON.parse((await download("Export JSON")).toString());
    assert.equal(config.widgets.length, 4);
    assert.equal(config.filters[0].values[0], "East");
    config.name = "Imported dashboard";
    await page.locator('input[type=file][accept=".json"]').setInputFiles({
      name: "board.json",
      mimeType: "application/json",
      buffer: Buffer.from(JSON.stringify(config)),
    });
    await page.getByText("Dashboard imported.", { exact: false }).waitFor();
    await button("New dashboard").click();
    await page
      .getByLabel("Dashboard template")
      .selectOption("Student performance");
    await page.getByLabel("Marks", { exact: true }).selectOption("value");
    await page.getByLabel("Subject", { exact: true }).selectOption("category");
    await button("Create dashboard").click();
    await page.waitForFunction(
      () =>
        document.querySelector(".boardhead input")?.value ===
        "Student performance",
    );
    assert.equal(await page.locator(".widget").count(), 4);
    await button("Statistical Analysis").click();
    await page
      .getByRole("heading", { name: "Descriptive statistics" })
      .waitFor();
    await page.getByLabel("Compare groups").selectOption("region");
    await page.getByRole("cell", { name: "East", exact: true }).waitFor();
    await button("Correlation").click();
    await ready();
    await page.getByLabel("Correlation method").selectOption("kendall");
    await ready();
    await button("Toggle theme").click();
    await ready();
    await button("Toggle theme").click();
    await page.setViewportSize({ width: 390, height: 844 });
    assert(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    assert.deepEqual(errors, []);
    assert.deepEqual(outside, []);
    console.log(
      "26 chart views, PNG/SVG/CSV, save, add to dashboard, widget drag/resize, filters, presentation, JSON round-trip, mapped template, statistics, themes and mobile layout passed.",
    );
  } finally {
    if (id) await page.request.delete(url + "/api/datasets/" + id);
    await browser.close();
  }
}
run().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
