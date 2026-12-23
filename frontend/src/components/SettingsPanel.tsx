import { useState } from "react";
import type { JsonSchema, SchemaProp } from "../api/types";

type Kind = "enum" | "boolean" | "number" | "range" | "text";

/** Velocity and frequency ranges are edited as "-150 to 200"; several ranges are separated by semicolons. */
export const rangeText = (v: unknown): string => !Array.isArray(v) || !v.length ? "" : (Array.isArray(v[0]) ? v as number[][] : [v as number[]]).map((r) => r.join(" to ")).join("; ");
export function parseRanges(text: string, many: boolean): number[] | number[][] | null | undefined {
  if (!text.trim()) return many ? [] : null;
  const rs = text.replace(/\u2212/g, "-").split(";").filter((x) => x.trim()).map((x) => (/^\s*(-?[\d.]+)\s*(?:to|,)\s*(-?[\d.]+)\s*$/.exec(x)?.slice(1) ?? []).map(Number));
  if (rs.some((r) => r.length !== 2 || r.some(Number.isNaN)) || (!many && rs.length > 1)) return undefined;    // not understood
  return many ? rs : rs[0];
}
const arrayProp = (p: SchemaProp) => [p, ...(p.anyOf ?? [])].find((a) => a.type === "array") as { items?: { type?: string } } | undefined;

export function fieldKind(p: SchemaProp): Kind {
  if (p.enum) return "enum";
  const types = [p.type, ...(p.anyOf ?? []).map((a) => a.type)].filter(Boolean);
  if (types.includes("array")) return "range";
  if (types.includes("boolean")) return "boolean";
  if (types.includes("number") || types.includes("integer")) return "number";
  return "text";
}

interface Props {
  schema: JsonSchema;
  values: Record<string, unknown>;
  onChange: (patch: Record<string, unknown>) => void;
  disabled?: boolean;
}

/** Settings form generated from the server's JSON schema (spec 09 section 4): no setting is hand-coded here. */
export function SettingsPanel({ schema, values, onChange, disabled }: Props) {
  const props = schema.properties ?? {};
  return (
    <div>
      {Object.entries(props).map(([key, p]) => (
        <Field key={key} name={key} prop={p} value={values[key] ?? p.default ?? null} onChange={(v) => onChange({ [key]: v })} disabled={disabled} />
      ))}
    </div>
  );
}

function Field({ name, prop, value, onChange, disabled }: { name: string; prop: SchemaProp; value: unknown; onChange: (v: unknown) => void; disabled?: boolean }) {
  const kind = fieldKind(prop);
  const many = arrayProp(prop)?.items?.type === "array";
  const def = prop.default ?? (many ? [] : null);     // the schema omits an empty-list default
  const changed = JSON.stringify(value) !== JSON.stringify(def);
  const [draft, setDraft] = useState<string | null>(null);
  const [bad, setBad] = useState(false);
  const label = prop.title ?? name;
  const common = { disabled, className: changed ? "changed" : undefined, "aria-label": label } as const;
  return (
    <div className="field">
      <label>{label}</label>
      {kind === "enum" && (
        <select {...common} value={String(value ?? "")} onChange={(e) => onChange(e.target.value)}>
          {prop.enum!.map((o) => <option key={o}>{o}</option>)}
        </select>
      )}
      {kind === "boolean" && <input {...common} type="checkbox" checked={Boolean(value)} onChange={(e) => onChange(e.target.checked)} />}
      {kind === "number" && (
        <input {...common} type="number" step="any" value={draft ?? (value === null ? "" : String(value))}
          placeholder={def === null ? "default" : undefined}
          onChange={(e) => setDraft(e.target.value)}
          onBlur={() => { if (draft !== null) { onChange(draft === "" ? null : Number(draft)); setDraft(null); } }} />
      )}
      {(kind === "range" || kind === "text") && (
        <input {...common} value={draft ?? (kind === "range" ? rangeText(value) : String(value ?? ""))} aria-invalid={bad} placeholder={kind === "range" ? (many ? "low to high; low to high" : "automatic") : "automatic"}
          onChange={(e) => { setDraft(e.target.value); setBad(false); }}
          onBlur={() => {
            if (draft === null) return;
            const v = kind === "range" ? parseRanges(draft, many) : draft.trim() || null;
            if (v === undefined) { setBad(true); return; }
            onChange(v); setDraft(null);
          }} />
      )}
      <div className="help">
        {bad && <span className="problem">Write a range as: low to high. </span>}{prop.description}{" "}
        {changed && <button className="link" onClick={() => onChange(def)}>reset</button>}
      </div>
    </div>
  );
}
