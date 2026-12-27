# Visualization Studio and dashboards

Choose an imported dataset or a saved cleaning version from **Active dataset**. Charts, saved specifications and dashboards belong to that selection. To analyze an in-progress cleaning draft, first use **Save version** in Data Cleaning.

## Create a sales dashboard

1. Select the fictional retail orders sample. If it is absent, open **Import dataset → Load Sample Dataset**.
2. Open **Dashboards → New dashboard → Sales analytics**.
3. Map revenue to `order_value`, order date to `order_date`, product category to `category` and region to `region`. Choose a name and create the dashboard.
4. Expand **Dashboard filters**, add a filter for `region`, choose **One of** and select the regions to compare. Every chart, KPI and table computes against the same filtered version.
5. Drag a widget by its handle or use **Earlier** and **Later**. Use **Edit** to set its column span, height or chart configuration. Add headings, notes, paged records or saved charts through **Add widget**.
6. **Save changes** persists the layout, filters and widget configurations. **Present** enlarges the dashboard and hides editing controls. Dashboard filters remain available. Use **Exit presentation** or Escape to return.

## Build a chart

Open **Visualization**, choose a chart type, assign compatible fields and inspect the live preview. Open **Recommendations** for reasons based on measured column types, cardinality, dataset size, skewness or correlation. These local rules offer starting configurations that can be edited.

The Fields panel controls mappings, aggregation, calendar intervals, sorting and display limits. Style controls supply a title, axis labels, palette, background, legend position, dimensions, scales, ranges and number formatting. Orientation applies to bar series. Axis and text settings have chart-dependent effects. Filters affect the chart's data before aggregation. A saved chart can be reopened from **Saved charts**. **Add to dashboard** places an independent copy of its specification in a new or existing dashboard.

| Family | Supported views | Required structure |
| --- | --- | --- |
| Comparisons | Vertical bar, horizontal bar, grouped bar, stacked bar, funnel, waterfall, radar | Grouping axis and measure or record count. Grouped and stacked bars need a second grouping field. Radar needs three or more categories. |
| Trends | Line, area, stacked area, time series | Axis and measure. Stacked area needs a series field. Calendar analysis requires a date field. |
| Composition | Pie, donut, treemap, sunburst | Nonnegative totals with positive sum. Sunburst requires two hierarchy levels. Treemap accepts one or two. |
| Distributions | Histogram, box, violin | A numerical field, optionally split by category. |
| Relationships | Scatter, bubble, heatmap, correlation matrix | Scatter requires two numerical fields. Bubble also needs a nonnegative size measure. Heatmap groups by two dimensions. Correlation needs at least two numerical fields. |
| 3D | Scatter, surface | Three numerical fields. Surface requires a complete rectangular aggregated X/Y grid with at least two coordinates on each axis. |
| Indicators | KPI, missing values by column | KPI uses a configured aggregation. Missing values counts null cells from the selected data. |

## Calculation conventions

- Filters run on the backend. Chart and dashboard conditions are combined with AND. **One of** matches any of the selected values within that field. Range endpoints are inclusive. **Contains** is a case-insensitive literal substring search. Use **Missing** and **Present** for nullness.
- Aggregations support sum, mean, median, minimum, maximum, record count, unique count, sample standard deviation and sample variance. Rows missing a grouping key are omitted from that group. Record count includes rows with missing measures. Other numerical reducers omit missing measures. An all-missing sum and a variance with insufficient observations are undefined.
- Percentage of total divides each group's sum by the filtered total and multiplies by 100. A standalone percentage KPI compares its filtered sum to that measure's sum across the selected source version. A zero denominator makes the result unavailable.
- Cumulative sum and running average operate on successive group totals in axis order, independently per colour group. Two grouping dimensions can be selected. A standalone unique-count KPI with an empty measure counts distinct full rows.
- **Time series** aggregates by calendar day, week ending Sunday, month, quarter or year, using UTC. Gaps remain missing. Rolling mean and sample deviation require a full window. Change and growth compare adjacent calendar periods. Missing prior observations and zero growth denominators suppress the comparison. Monthly seasonality averages observed monthly aggregates by month of year and requires 24 observed months.
- A date-based KPI shows the latest period and a sparkline of up to 24 periods. Observed KPIs show an absolute delta only when the previous period has a value. Choose **Growth %** for percentage change.
- **Statistical Analysis** provides grouped counts, quartiles, mean, standard deviation, extrema, skewness and excess kurtosis. Histograms, box plots, violin plots and category counts provide distribution views. Undefined estimates display as a dash.
- Correlation uses pairwise complete observations. Pearson measures linear association, Spearman compares ranks and Kendall tau-b accounts for ties. Constant fields have undefined coefficients. The coefficient table includes the pair count and identifies associations at or beyond ±0.7. Choose **Explore scatter pair** to inspect the first selected pair, then change either field. Correlation does not establish causation.

## Dashboard templates and storage

**Sales analytics** maps revenue, order date, product category and region. **Student performance** maps marks and subject. **Financial analytics** maps income, expenses, posting date and category. **Exploratory analysis** maps a numerical measure and optionally a comparison measure and category. **Blank** starts without widgets.

For a student example, import the fictional [student results](../data/samples/student_results.csv) and map marks and subject. For financial analytics, import the fictional [monthly finances](../data/samples/monthly_finances.csv) and map income, expenses, month and category. Both files use the ordinary import flow.

Templates use explicitly mapped local data. The grid stores widget order, column spans and heights, then uses CSS Grid to place widgets into available rows. Narrow screens stack widgets into one column. Saved changes include a revision number. If another tab has saved a newer revision, reopen the saved dashboard before editing further. Save changes before navigating away.

## Exports

- **PNG** and **SVG** download the rendered chart. WebGL layers may be embedded as raster images within an SVG.
- **CSV** downloads the bounded chart data, including the displayed aggregate groups or sampled raw observations. Formula-like text is escaped for spreadsheet applications.
- **Export JSON** downloads dashboard configuration including mappings, filters, widget order and size. It contains configuration values such as filter literals. Dataset records are stored separately.
- **Import JSON** validates the configuration against the selected local dataset and creates a new dashboard. Unknown configuration properties, incompatible fields and duplicate widget IDs are rejected.
- Whole-dashboard image capture is unavailable. Use presentation mode, individual chart exports or dashboard JSON.

## API and performance

The routes below follow `/api/datasets/{dataset_id}/studio`. The local API reference exposes complete request schemas.

| Route | Purpose |
| --- | --- |
| POST /figure | Calculate Plotly traces, bounded underlying rows, source counts and sampling notes from a chart specification and dashboard filters |
| POST /csv | Export the same calculation as CSV |
| GET /recommendations | Return editable chart specifications with rule explanations |
| GET /statistics | Return full-data numerical summaries for field and optional group |
| GET /options | Search distinct filter values for a field, up to 100 matches per request |
| POST /table | Return a filtered page of 20 records and up to 100 columns |
| GET or POST /charts | List or save chart specifications |
| GET or POST /boards | List dashboards or create one from a validated configuration |
| POST /boards/{board_id} | Save name, widgets, layout and filters with the expected revision |
| DELETE /boards/{board_id} | Delete a dashboard using the expected revision |
| POST /template | Create a dashboard using a named template and field mappings |

Raw distribution and scatter plots default to 500 observations and accept a limit from 5 to 5,000. Oversize raw views use a deterministic sample. Aggregated charts calculate on the full filtered frame before limiting the displayed groups. Notes report truncation or sampling. Time-series views retain the latest configured periods. Correlation accepts up to 24 fields. Heatmaps and surfaces reject oversized grids before allocating the pivot matrix.

The API caches the last 12 successful figure specifications against the immutable dataset version and filters. Browser requests are debounced and obsolete requests are cancelled. Analysis still uses in-memory Pandas frames, and exact correlations on large frames may take time. The full Plotly asset loads when the studio needs it.

## Verification

Run the backend tests from the project root after setup:

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
```

Start the local app with `.\start.bat`. In a second PowerShell window, run:

```powershell
node tests/studio_browser.cjs
```

The browser test creates a fictional dataset, exercises the studio and removes its fixture. It defaults to installed Microsoft Edge on Windows. Set `DATALENS_BROWSER` to another local Chromium executable or `DATALENS_TEST_URL` to a different loopback frontend port. Playwright Core is a development dependency and uses the local browser installation. Run `npm run build` in `frontend` for the production bundling and TypeScript checks.



## Phase 3 file inventory

| Area | Added | Updated |
| --- | --- | --- |
| Backend | `backend/app/api/studio.py`, `backend/app/services/studio_models.py`, `backend/app/services/visualization.py` | `backend/app/main.py`, `backend/app/services/store.py`, `backend/requirements.txt` |
| Frontend | `frontend/src/Studio.tsx`, `frontend/src/StudioPlot.tsx`, `frontend/src/StudioControls.tsx`, `frontend/src/Boards.tsx`, `frontend/src/studioModel.ts`, `frontend/src/studio.css`, `frontend/src/local-assets.d.ts` | `frontend/src/main.tsx`, `frontend/package.json`, `frontend/package-lock.json` |
| Samples | `data/samples/student_results.csv`, `data/samples/monthly_finances.csv` | |
| Tests | `tests/test_studio.py`, `tests/studio_browser.cjs` | |
| Documentation | `docs/visualization.md` | `README.md`, `docs/architecture.md` |

Startup also adds the charts and boards tables to the local runtime database under data/uploads. The database remains excluded from version control.
