// Fails if the built UI references any remote resource (spec 13 section 5, rule 4).
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";

const root = new URL("../../src/h1explorer/web/", import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1");
const bad = [];
const allowed = [/w3\.org/, /reactjs\.org/, /github\.com/, /mozilla\.org/, /plot\.ly/, /plotly\.com/, /threejs\.org/];
function walk(d) {
  for (const f of readdirSync(d)) {
    const p = join(d, f);
    if (statSync(p).isDirectory()) walk(p);
    else if (/\.(html|css)$/.test(f)) {
      for (const m of readFileSync(p, "utf8").matchAll(/(?:src|href)=["'](https?:\/\/[^"']+)/g)) bad.push(`${p}: ${m[1]}`);
      for (const m of readFileSync(p, "utf8").matchAll(/url\(\s*["']?(https?:\/\/[^)"']+)/g)) bad.push(`${p}: ${m[1]}`);
    } else if (f.endsWith(".js")) {
      // external loads would appear as fetch/import/script src of a literal URL
      for (const m of readFileSync(p, "utf8").matchAll(/(?:import\(|fetch\(|\.src\s*=)\s*["'`](https?:\/\/[^"'`]+)/g))
        if (!allowed.some((a) => a.test(m[1]))) bad.push(`${p}: ${m[1]}`);
    }
  }
}
walk(root);
if (bad.length) { console.error("Remote references found:\n" + bad.join("\n")); process.exit(1); }
console.log("offline check passed");
