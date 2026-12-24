import type { ReactNode } from "react";

const inline = (s: string): ReactNode[] => s.split(/(\*\*[^*]+\*\*|`[^`]+`)/).map((x, i) => (x.startsWith("**") ? <b key={i}>{x.slice(2, -2)}</b> : x.startsWith("`") ? <code key={i}>{x.slice(1, -1)}</code> : x));
const cells = (row: string) => row.replace(/^\||\|$/g, "").split(/(?<!\\)\|/).map((c) => c.trim().replace(/\\\|/g, "|"));

/** Renders the Markdown the server writes for methods.md: headings, paragraphs, bold, code, lists and tables. */
export function Markdown({ text }: { text: string }) {
  return <div className="md">{text.trim().split(/\n{2,}/).map((block, i) => {
    const h = /^(#{1,3}) (.*)$/.exec(block), lines = block.split("\n");
    if (h) { const T = `h${h[1].length + 1}` as "h2" | "h3" | "h4"; return <T key={i}>{h[2]}</T>; }
    if (block.startsWith("- ")) return <ul key={i}>{lines.map((l) => <li key={l}>{inline(l.slice(2))}</li>)}</ul>;
    if (block.startsWith("|")) return <div className="scroll" key={i}><table><thead><tr>{cells(lines[0]).map((c) => <th key={c}>{c}</th>)}</tr></thead>
      <tbody>{lines.slice(2).map((l, k) => <tr key={k}>{cells(l).map((c, j) => <td key={j}>{inline(c)}</td>)}</tr>)}</tbody></table></div>;
    return <p key={i}>{inline(block)}</p>;
  })}</div>;
}
