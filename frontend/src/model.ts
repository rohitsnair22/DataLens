import { useEffect, useState } from "react";

export type Field = {
  name: string;
  type: string;
  dtype: string;
  missing: number;
  missing_pct: number;
  unique: number;
};
export type Dataset = {
  id: string;
  name: string;
  sample: boolean;
  rows: number;
  columns: number;
  missing: number;
  duplicates: number;
  numerical: number;
  categorical: number;
  size: number;
  memory: number;
  created: string;
};
export type Meta = Dataset & { fields: Field[] };
export type Quality = {
  score: number;
  completeness: number;
  distinct_rows: number;
};
export type ChartData = {
  types: Record<string, number>;
  missing: Record<string, number>;
  histogram?: { x: number[]; y: number[]; edges: number[] };
  frequencies?: { label: string; count: number }[];
};
export async function api<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch("/api" + path, options);
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw Error(
      typeof body?.detail === "string"
        ? body.detail
        : Array.isArray(body?.detail)
          ? body.detail
              .map(
                (e: { msg: string; loc: unknown[] }) =>
                  e.loc.slice(1).join(".") + " " + e.msg,
              )
              .join(" · ")
          : "Request failed (" + response.status + ").",
    );
  }
  return response.status === 204 ? (undefined as T) : response.json();
}
export function useData<T>(path: string) {
  const [state, setState] = useState<{
    path: string;
    data?: T;
    error?: string;
  }>({ path: "" });
  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    api<T>(path, { signal: controller.signal })
      .then((data) => setState({ path, data }))
      .catch((e) => {
        if (!controller.signal.aborted) setState({ path, error: e.message });
      });
    return () => controller.abort();
  }, [path]);
  return path === state.path ? state : { path };
}
export const fmt = (n: number) =>
  n.toLocaleString(undefined, { maximumFractionDigits: 2 });
export const bytes = (n: number) =>
  n >= 1048576 ? fmt(n / 1048576) + " MB" : fmt(n / 1024) + " KB";
export function upload(
  file: File,
  onProgress: (n: number) => void,
): Promise<Dataset> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/datasets");
    xhr.responseType = "json";
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable)
        onProgress(Math.round((e.loaded / e.total) * 100));
    };
    xhr.onerror = () =>
      reject(Error("Upload interrupted. Check the local server."));
    xhr.onload = () =>
      xhr.status === 201
        ? resolve(xhr.response)
        : reject(Error(xhr.response?.detail || "Upload failed."));
    const form = new FormData();
    form.append("file", file);
    xhr.send(form);
  });
}
