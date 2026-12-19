import type { ReactNode } from "react";

export function StepHeader({ title, purpose, children }: { title: string; purpose: string; children?: ReactNode }) {
  return (
    <div className="row" style={{ justifyContent: "space-between", marginBottom: 16 }}>
      <div><h2>{title}</h2><div className="muted">{purpose}</div></div>
      <div className="row">{children}</div>
    </div>
  );
}
