import pandas as pd
from .analysis import kind
from .transform import Operation, dates


def recommendations(d: pd.DataFrame) -> list[dict]:
    result = []

    def add(
        issue, count, explanation, tool, method, c=None, severity="Review", **kwargs
    ):
        if count:
            op = Operation(tool=tool, method=method, columns=[c] if c else [], **kwargs)
            result.append(
                dict(
                    issue=issue,
                    count=int(count),
                    column=c,
                    severity=severity,
                    explanation=explanation,
                    operation=op.model_dump(),
                )
            )

    add(
        "Repeated records",
        d.duplicated().sum(),
        "Later rows match an earlier row in every column.",
        "Duplicates",
        "first",
    )
    for c, s in d.items():
        valid = s.dropna()
        if valid.empty:
            add(
                "Empty column",
                len(d),
                "Every value is missing.",
                "Columns",
                "remove",
                c,
                "High",
            )
            continue
        if s.isna().mean() > 0.3:
            add(
                "Frequent missing values",
                s.isna().sum(),
                "More than 30% of values are missing. Review a typical replacement.",
                "Missing",
                "median" if kind(s) == "Numerical" else "mode",
                c,
            )
        if valid.nunique() == 1:
            add(
                "Constant column",
                len(valid),
                "Only one distinct value is present.",
                "Columns",
                "remove",
                c,
            )
        if kind(s) == "Numerical":
            q1, q3 = s.quantile([0.25, 0.75])
            spread = q3 - q1
            add(
                "Potential outliers",
                ((s < q1 - 1.5 * spread) | (s > q3 + 1.5 * spread)).sum(),
                "Values outside the 1.5 IQR fences merit inspection.",
                "Outliers",
                "keep",
                c,
                extra="IQR",
                number=1.5,
            )
        if kind(s) == "Categorical" and all(isinstance(v, str) for v in valid):
            t = valid.astype("string")
            add(
                "Outer whitespace",
                t.ne(t.str.strip()).sum(),
                "Leading or trailing spaces affect category matching.",
                "Text",
                "trim",
                c,
            )
            groups = t.groupby(t.str.lower()).transform("nunique") > 1
            add(
                "Inconsistent capitalization",
                groups.sum(),
                "Some labels differ only by capitalization.",
                "Text",
                "lowercase",
                c,
            )
            if pd.to_numeric(t, errors="coerce").notna().all():
                add(
                    "Numeric text",
                    len(t),
                    "All observed strings parse as numbers. Inspect identifiers before converting.",
                    "Convert",
                    "float",
                    c,
                )
            elif (
                t.str.match(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}").all()
                and dates(t, "%Y/%m/%d").notna().all()
            ):
                add(
                    "Date text",
                    len(t),
                    "Year-first date strings can use a datetime type.",
                    "Convert",
                    "datetime",
                    c,
                    extra="%Y/%m/%d",
                )
            elif (
                t.str.match(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}").all()
                and t.str.contains("/").any()
                and t.str.contains("-").any()
            ):
                add(
                    "Mixed date separators",
                    t.str.contains("/").sum(),
                    "Normalize year-first date separators before conversion.",
                    "Text",
                    "replace",
                    c,
                    value="/",
                    extra="-",
                )
    return result
