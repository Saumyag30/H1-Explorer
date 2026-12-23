import type { ReactNode } from "react";

/** A value that shows its formula on hover (spec 09 'NumberWithSource'; full provenance drawer comes later). */
export function Num({ value, unit, formula, digits = 2 }: { value: number | string; unit?: string; formula: string; digits?: number }) {
  const text = typeof value === "number" ? (Math.abs(value) >= 1e6 ? value.toExponential(digits) : value.toFixed(digits)) : value;
  return <span className="value mono" title={formula}>{text}{unit ? (unit === "°" ? unit : ` ${unit}`) : ""}</span>;
}

export function Row({ label, children }: { label: string; children: ReactNode }) {
  return <tr><th>{label}</th><td>{children}</td></tr>;
}
