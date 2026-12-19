import { useState } from "react";
import type { JsonSchema, SchemaProp } from "../api/types";

type Kind = "enum" | "boolean" | "number" | "text";

export function fieldKind(p: SchemaProp): Kind {
  if (p.enum) return "enum";
  const types = [p.type, ...(p.anyOf ?? []).map((a) => a.type)].filter(Boolean);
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
  const def = prop.default ?? null;
  const changed = JSON.stringify(value) !== JSON.stringify(def);
  const [draft, setDraft] = useState<string | null>(null);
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
      {kind === "text" && <input {...common} value={String(value ?? "")} onChange={(e) => onChange(e.target.value)} />}
      <div className="help">
        {prop.description}{" "}
        {changed && <button style={{ padding: "0 6px", fontSize: 12 }} onClick={() => onChange(def)}>reset</button>}
      </div>
    </div>
  );
}
