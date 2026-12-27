declare module "plotly.js-cartesian-dist-min" {
  const plotly: {
    react: (
      node: HTMLElement,
      data: unknown[],
      layout: object,
      config: object,
    ) => Promise<void>;
    purge: (node: HTMLElement) => void;
    Plots: { resize: (node: HTMLElement) => Promise<void> };
  };
  export default plotly;
}
