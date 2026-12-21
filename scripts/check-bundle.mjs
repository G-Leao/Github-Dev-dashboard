// Orçamento de bundle: falha se algum chunk JS passar do limite (gzip).
import { readdirSync, readFileSync } from "node:fs";
import process from "node:process";
import { gzipSync } from "node:zlib";

const LIMITS = { entry: 90, charts: 130, react: 90, page: 30 }; // KB gzip
const dir = "dist/assets";
let failed = false;
for (const f of readdirSync(dir).filter((n) => n.endsWith(".js"))) {
  const kb = gzipSync(readFileSync(`${dir}/${f}`)).length / 1024;
  const kind = f.startsWith("charts") ? "charts" : f.startsWith("react") ? "react" : f.startsWith("index") ? "entry" : "page";
  const ok = kb <= LIMITS[kind];
  failed ||= !ok;
  console.log(`${ok ? "ok  " : "FAIL"} ${f} ${kb.toFixed(1)} KB gzip (limite ${LIMITS[kind]})`);
}
process.exit(failed ? 1 : 0);
