// ct-006: run the cost-per-1,000 page's inline calculator outside a browser and print what it shows.
// Usage: node ct-006/calc_probe.mjs <web-scraping-api-cost-per-1000-requests.html>
// The page's one inline script that defines the calculator (the one with "cpk-vol") runs in a vm context whose
// document.getElementById returns plain stub elements; each case sets the volume and request type and fires the
// handlers the script registered. Nothing is fetched and no browser starts.
import fs from "node:fs";
import vm from "node:vm";

const html = fs.readFileSync(process.argv[2], "utf8");
const scripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)].map((m) => m[1]);
const code = scripts.find((s) => s.includes("cpk-vol"));
if (!code) { console.error("calculator script not found"); process.exit(2); }

const els = {};
const handlers = {};
const document = {
  getElementById(id) {
    if (!els[id]) {
      els[id] = { id, value: "", textContent: "", hidden: false,
        addEventListener(ev, fn) { (handlers[id + ":" + ev] ||= []).push(fn); } };
    }
    return els[id];
  },
};
els["cpk-vol"] = document.getElementById("cpk-vol");
els["cpk-type"] = document.getElementById("cpk-type");
els["cpk-vol"].value = "100000";
els["cpk-type"].value = "basic";
vm.runInNewContext(code, { document });

const cases = [[100000, "basic"], [1000000, "basic"], [1500000, "basic"], [5000000, "basic"], [8250000, "basic"],
  [9000000, "basic"], [12000000, "basic"], [100000, "js"], [1375000, "js"], [1500000, "js"]];
for (const [n, t] of cases) {
  els["cpk-vol"].value = String(n);
  els["cpk-type"].value = t;
  for (const fn of handlers["cpk-vol:input"] || []) fn();
  const scrapfly = (els["cpk-detail"].textContent.startsWith("Scrapfly") ? "BEST: " + els["cpk-detail"].textContent : "")
    || ((els["cpk-others"].textContent.match(/Scrapfly[^;.]*(?:\.\d+[^;.]*)*/) || ["(Scrapfly not listed)"])[0]);
  console.log(`${n.toLocaleString("en-US")} ${t}: ${scrapfly}`);
}
