// Runs the Explorer's own stationCheck and checkSummary (prototypes/galileo-explorer/explorer.js, copied by text, not
// re-written) on a manifest read from stdin and prints their output as JSON. Used by tests/test_galileo_build_explorer.py.
"use strict";
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const dir = path.join(__dirname, "..", "..", "prototypes", "galileo-explorer");
const src = fs.readFileSync(path.join(dir, "explorer.js"), "utf8");
const a = src.indexOf("const pct = "), b = src.indexOf("function spatialCheckHtml");
if (a < 0 || b < a) throw new Error("stationCheck block not found in explorer.js");
const m = JSON.parse(fs.readFileSync(0, "utf8"));
const ctx = { EM: require(path.join(dir, "explorer_model.js")), X: { flow: m.flow, spatial: m.spatial }, Math, Number, Object };
vm.createContext(ctx);
vm.runInContext(src.slice(a, b) + "\nthis.out = { rows: stationCheck('F1903'), sum: checkSummary(stationCheck('F1903')) };", ctx);
process.stdout.write(JSON.stringify(ctx.out));
