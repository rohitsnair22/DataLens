export const methods = {
  Missing: [
    "median",
    "mean",
    "mode",
    "custom",
    "forward",
    "backward",
    "drop rows",
    "drop columns",
  ],
  Duplicates: ["first", "last", "all"],
  Columns: [
    "rename",
    "remove",
    "move to front",
    "duplicate",
    "combine",
    "split",
    "uppercase",
    "lowercase",
    "snake_case",
    "add",
    "subtract",
    "multiply",
    "divide",
  ],
  Convert: ["integer", "float", "string", "boolean", "datetime", "category"],
  Filter: ["keep matching"],
  Outliers: ["keep", "remove", "replace", "cap"],
  Text: [
    "trim",
    "spaces",
    "uppercase",
    "lowercase",
    "title",
    "replace",
    "remove characters",
    "empty to missing",
  ],
  Numeric: [
    "min-max",
    "z-score",
    "robust",
    "round",
    "absolute",
    "multiply",
    "divide",
    "log",
    "bin",
  ],
  Date: [
    "datetime",
    "year",
    "month",
    "day",
    "weekday",
    "quarter",
    "hour",
    "format",
  ],
};
export type Tool = keyof typeof methods;
export const ops = [
  "equals",
  "not equal",
  "greater",
  "less",
  "at least",
  "at most",
  "contains",
  "excludes",
  "starts",
  "ends",
  "between",
  "empty",
  "present",
];
export type Condition = {
  column: string;
  op: string;
  value: string;
  end: string;
};
export type Op = {
  tool: Tool;
  method: string;
  columns: string[];
  value: string;
  extra: string;
  number: number;
  conditions: Condition[];
  join: "AND" | "OR";
  coerce: boolean;
  records: number[] | null;
  lower?: number | null;
  upper?: number | null;
};
export function fresh(tool: Tool, column: string): Op {
  return {
    tool,
    method: methods[tool][0],
    columns: tool === "Duplicates" ? [] : column ? [column] : [],
    value: "",
    extra: tool === "Outliers" ? "IQR" : "",
    number: tool === "Outliers" ? 1.5 : 1,
    conditions: [{ column, op: "equals", value: "", end: "" }],
    join: "AND",
    coerce: false,
    records: null,
  };
}
export const help: Record<string, string> = {
  mean: "Use for roughly symmetric measurements without strong outliers.",
  median: "Use a middle value for skewed measurements.",
  mode: "Use the most frequent observed category or value.",
  forward: "Carry the previous observed value forward in current row order.",
  backward: "Carry the next observed value backward in current row order.",
  custom: "Supply a domain-appropriate replacement.",
  "drop rows": "Discard rows missing any selected field.",
  "drop columns":
    "Remove selected columns whose missing percentage exceeds the threshold.",
  first: "Keep the first row in each duplicate group.",
  last: "Keep the last row in each duplicate group.",
  all: "Remove every occurrence of repeated records.",
  "min-max": "Scale the observed range to 0–1.",
  "z-score":
    "Center at the mean and divide by the population standard deviation.",
  robust: "Center at the median and divide by the interquartile range.",
  round: "Round to the chosen decimal precision.",
  absolute: "Return the magnitude of each value.",
  multiply: "Multiply the selected values.",
  divide: "Divide in operand order. Zero divisors are rejected.",
  log: "Use the natural logarithm of positive values.",
  bin: "Group values into ordered, right-closed intervals.",
  "move to front":
    "Selected columns move first in selection order. Select all columns in the desired order to reorder the entire table.",
};
