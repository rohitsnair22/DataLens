# Data cleaning workspace

Select **Data Cleaning** in the sidebar and choose a dataset. Its working draft is shared across local browser tabs and persists across restarts. The dashboard and dataset explorer show the selected saved dataset. **Save version** makes a draft available in both places.

## Try the retail orders sample

1. Choose **Duplicates → first** with no columns checked. Inspect the matching source records. The unmodified sample has eight later occurrences of identical rows. The preview contains 824 records.
2. Choose **Apply transformation** and confirm. Open **Compare** to inspect the original and working counts, the quality score and a page from each dataset. Source row numbers stay fixed after filtering and deduplication.
3. For **Missing → median**, select only `order_value`. Check the affected rows and the proposed values before confirming. Use **Undo** and **Redo** to inspect either state.
4. Save a named version, or open **Export** and download the working data. Original export starts from the selected version's baseline. Columns can be selected independently for each export.

## Transformation reference

| Tool | Controls and conventions |
| --- | --- |
| Missing | Count and percentage by field. Remove rows missing any selected field, or remove selected columns above a percentage threshold. Fill by mean, median, mode, literal value, forward fill or backward fill. Forward and backward use current row order. Missing values with no neighbor in the requested direction remain missing. |
| Duplicates | Use all columns or a selected key. Keep the first or last row in each group, or remove every occurrence of repeated keys. |
| Columns | Rename, remove, copy, split on a literal delimiter, join columns with a separator, standardize names or move selected columns to the front in selection order. To reorder all fields, select them in the desired sequence. Build a derived numerical field by choosing two columns in operand order and an arithmetic operator. |
| Convert | Integer, float, string, nullable Boolean, datetime or categorical. Boolean input accepts true/false and 1/0. Invalid conversions report counts and examples. Replacing invalid inputs with missing values requires a checkbox and confirmation. |
| Filter | Add conditions and combine with AND or OR. Compare values, test text prefixes, suffixes or substrings, select empties, and use inclusive numeric or datetime ranges. Comparisons use field types. Apply and save to keep a filtered version. |
| Outliers | Choose a numerical field. IQR fences are Q1 − k × IQR and Q3 + k × IQR. Z-score fences use the mean ± k population standard deviations. Inspect counts, ranges, the five-number box plot and example records. Keep, remove, replace or cap detected values. Enter source row numbers to limit treatment. Custom cap bounds default to the detection fences. |
| Text | Trim, collapse whitespace, change case, replace a literal substring, strip selected characters or map blank strings to missing. Chain replacements as separate steps. |
| Numeric | Min-max, population Z-score and median/IQR scaling. A zero scale uses a divisor of one after centering. Also supports rounding, absolute value, constant multiplication or division, natural log and binning with ascending edges covering the observed data. |
| Date | Parse ISO datetimes or supply a Python format such as `%d/%m/%Y`. Parsed dates use UTC. Extract year, month, day, weekday, quarter or hour, or format values as text. Duplicate a source field first to retain both representations in the working table. |

**Recommendations** runs deterministic rules for duplicates, missingness, constant or empty columns, numerical outliers, whitespace, case variants and likely numeric or date text. Suggestions include observed counts and explanations. Preview displays the proposed effect. Apply still opens a confirmation dialog.

## History and versions

SQLite stores a list of parameterized steps per dataset, an active step count and a monotonically increasing revision. The server replays the active prefix against the baseline. Preview performs the same computation in memory. Apply and history commands verify the revision inside a write transaction, so a stale browser cannot overwrite newer changes. Undo moves the cursor back. Redo moves it forward. Reset returns to the baseline. Applying a new step after undo starts a branch and discards the former redo steps.

Each log entry includes a UTC timestamp, operation, parameters, affected rows and columns, and structural changes. Explicitly saving a version creates a new library entry with an independent copy of the original bytes and a baseline recipe. This keeps the saved entry usable after deletion of its parent. Minor transformations store only instructions and counts. The source upload bytes are never rewritten by cleaning.

## Cleaning API

All paths below follow `/api/datasets/{uuid}/cleaning`. The local interactive API reference documents the request models.

| Route | Purpose |
| --- | --- |
| GET base, optional page | Quality profiles, column missingness, original and working previews, change summary, rule-based recommendations and history |
| POST /preview | Evaluate an operation with the supplied revision. Return affected counts, proposed records and method-specific diagnostics. |
| POST /apply | Commit a previewed operation with the current revision and explicit confirmation. Invalid-value coercion also requires the operation's coerce flag. |
| POST /undo, /redo, /reset | Move the history cursor. Reset requires confirmation. |
| POST /save | Save a named library version and return its dataset UUID. |
| GET /export | Choose csv, xlsx, json, history or summary. Select the baseline with original=true. Repeat columns query parameters to project fields. |

For example, preview exact deduplication with this JSON body. Use the revision returned by the workspace endpoint.

```json
{"revision":0,"operation":{"tool":"Duplicates","method":"first","columns":[]}}
```

CSV and Excel exports prefix formula-like text and headers with an apostrophe. Datetimes export in ISO format. JSON preserves scalar values and writes missing cells as null. History and summary reports use JSON.

## Limits

- Transformations and exports run in memory. Replay time grows with file size and active history length.
- The comparison is paged in groups of 15 records. Live previews and matching-record examples are bounded. Counts cover the full dataset.
- Each filter uses one AND/OR group. Chain filters for additional constraints. Date ranges are inclusive of the exact endpoints supplied.
- A zero-row result can be previewed. Saving a working dataset requires at least one record and one column. Name collisions, zero divisors and out-of-domain logs produce validation errors.
- The original export serializes the baseline table. It does not recreate workbook styling, formulas or additional worksheets.
- Automatic date parsing is intentionally limited to ISO formats. Use an explicit format for regional dates. Review potential numeric identifiers before conversion, especially values with leading zeros.
