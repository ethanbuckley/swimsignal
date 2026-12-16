// Draws the reference from /openapi.json and the examples. No libraries, nothing fetched from another host.
"use strict";

const el = (tag, attrs = {}, ...kids) => {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") n.className = v; else if (k === "text") n.textContent = v; else n.setAttribute(k, v);
  }
  for (const k of kids) if (k != null) n.append(k);
  return n;
};
const getJSON = (u) => fetch(u).then((r) => (r.ok ? r.json() : Promise.reject(new Error(`${u}: ${r.status}`))));

function table(cols, rows) {
  const t = el("table");
  t.append(el("thead", {}, el("tr", {}, ...cols.map((c) => el("th", { text: c })))));
  const b = el("tbody");
  for (const r of rows) b.append(el("tr", {}, ...r.map((c) => (c instanceof Node ? el("td", {}, c) : el("td", { text: c ?? "" })))));
  t.append(b);
  return t;
}

function typeOf(s) {
  if (!s) return "";
  if (s.$ref) return s.$ref.split("/").pop();
  if (s.anyOf) return s.anyOf.map(typeOf).join(" | ");
  if (s.const !== undefined) return JSON.stringify(s.const);
  if (s.enum) return s.enum.map((x) => JSON.stringify(x)).join(" | ");
  const t = Array.isArray(s.type) ? s.type.join(" | ") : s.type || "any";
  return s.type === "array" || (Array.isArray(s.type) && s.type.includes("array")) ? `${t} of ${typeOf(s.items)}` : t;
}

function schemaTree(spec, s, depth = 0, seen = new Set()) {
  const ul = el("ul");
  const resolve = (x) => (x && x.$ref ? spec.components.schemas[x.$ref.split("/").pop()] : x);
  let node = resolve(s);
  if (node && node.anyOf) node = resolve(node.anyOf.find((a) => !(a.$ref || "").endsWith("/Withheld") && a.type !== "null"));
  if (!node || !node.properties || depth > 3) return null;
  for (const [k, v] of Object.entries(node.properties)) {
    const li = el("li", {}, el("span", { text: k }), el("span", { class: "t", text: `  ${typeOf(v)}` }));
    if (v.description) li.append(el("span", { class: "t", text: `  ${v.description}` }));
    const inner = v.items || v;
    const name = (inner.$ref || "").split("/").pop() || (inner.anyOf && (inner.anyOf[0].$ref || "").split("/").pop());
    if (name && !seen.has(name) && name !== "Withheld") {
      const sub = schemaTree(spec, inner, depth + 1, new Set([...seen, name]));
      if (sub) li.append(sub);
    } else if (inner.properties) {
      const sub = schemaTree(spec, inner, depth + 1, seen);
      if (sub) li.append(sub);
    }
    ul.append(li);
  }
  return ul;
}

async function main() {
  const spec = await getJSON("/openapi.json");
  const index = await getJSON("/examples/index.json").catch(() => ({}));

  fetch("/v1/status").then((r) => r.json()).then((b) => {
    document.getElementById("live-check").textContent =
      `The local API is answering. Data generated ${b.data.generated_at}; ${b.data.build.spots ?? "?"} places in that build.`;
  }).catch(() => {
    document.getElementById("live-check").textContent =
      "The local API is not answering here, so the examples below are the saved ones.";
  });

  const cov = await getJSON("/examples/coverage.json");
  const capWrap = document.getElementById("capability-table");
  capWrap.replaceChildren(table(["Capability", "Status", "Nations", "Note"],
    cov.data.capabilities.map((c) => [c.capability, el("span", { class: "status", text: c.status }),
      c.nations.join(", "), c.note])));

  const srcs = await getJSON("/examples/sources.json");
  const srcWrap = document.getElementById("source-table");
  srcWrap.replaceChildren(table(["Source", "Used for", "Licence", "Paid API may pass it on?"],
    srcs.data.sources.map((s) => {
      const name = el("span", { id: s.id, text: s.name });
      const verdict = {
        open: "Yes, with attribution",
        open_share_alike: "Yes, under the same licence",
        access_terms: "Not on the free route: needs a paid plan or another route",
        permission_needed: "Not yet: needs written permission",
        not_redistributable: "No: terms forbid it",
      }[s.api_status];
      return [name, s.used_for.join("; "), s.licence, el("span", {}, el("span", { class: "status", text: s.api_status }),
        document.createTextNode(` ${verdict}. `), el("small", { text: s.notes }))];
    })));

  const wrap = document.getElementById("endpoints");
  wrap.replaceChildren();
  const byTag = {};
  for (const [path, item] of Object.entries(spec.paths)) {
    const op = item.get;
    (byTag[op.tags[0]] ||= []).push([path, op]);
  }
  for (const [tag, ops] of Object.entries(byTag)) {
    wrap.append(el("h3", { class: "tag-heading", text: tag }));
    for (const [path, op] of ops) {
      const box = el("div", { class: "endpoint", id: op.operationId });
      box.append(el("h3", { text: `GET ${path}` }));
      box.append(el("p", { class: "summary", text: op.summary }));
      box.append(el("p", { class: "meta", text: `Capability: ${op["x-capability-status"]}. ${op.description || ""}` }));
      const params = op.parameters.filter((p) => p.in !== "header");
      if (params.length) {
        box.append(table(["Parameter", "In", "Type", "About"], params.map((p) =>
          [p.name + (p.required ? " (required)" : ""), p.in, typeOf(p.schema), p.description || (p.example ? `e.g. ${p.example}` : "")])));
      }
      const content = Object.values(op.responses["200"].content)[0];
      const tree = schemaTree(spec, content.schema.properties.data);
      if (tree) {
        const d = el("details", {}, el("summary", { text: "Response fields (data)" }));
        d.append(el("div", { class: "schema" }, tree));
        box.append(d);
      }
      const ex = content.examples && content.examples.fixture.externalValue;
      if (ex) {
        const name = ex.split("/").pop().replace(".json", "");
        const d = el("details", {}, el("summary", { text: "Example answer" }));
        const pre = el("pre", {}, el("code", { text: "Loading…" }));
        d.append(pre);
        d.addEventListener("toggle", () => {
          if (d.open && pre.textContent === "Loading…") {
            getJSON(`/${ex}`).then((b) => { pre.firstChild.textContent = JSON.stringify(b, null, 2); });
          }
        });
        box.append(d);
        const req = index[name];
        for (const extra of Object.entries(index).filter(([k, v]) => k !== name && v.spec_path === path)) {
          const [n2, r2] = extra;
          const d2 = el("details", {}, el("summary", { text: `Example answer, ${r2.profile} profile` }));
          const p2 = el("pre", {}, el("code", { text: "Loading…" }));
          d2.append(p2);
          d2.addEventListener("toggle", () => getJSON(`/examples/${n2}.json`).then((b) => { p2.firstChild.textContent = JSON.stringify(b, null, 2); }));
          box.append(d2);
        }
        if (req) {
          const url = req.path + (req.query ? `?${req.query}` : "");
          const key = DEMO_KEYS[req.profile];
          box.append(el("p", { class: "meta" }, el("code", { text: `curl -s -H "X-API-Key: ${key}" http://127.0.0.1:8813${url}` })));
          const btn = el("button", { class: "try", type: "button", text: "Ask the local API" });
          const out = el("pre", { hidden: "" }, el("code"));
          btn.addEventListener("click", async () => {
            out.hidden = false;
            try {
              const r = await fetch(url, { headers: { "X-API-Key": key } });
              const rl = r.headers.get("RateLimit");
              out.firstChild.textContent = `${r.status}${rl ? `  RateLimit: ${rl}` : ""}\n` + JSON.stringify(await r.json(), null, 2);
            } catch (e) { out.firstChild.textContent = `The local API did not answer: ${e.message}`; }
          });
          box.append(btn, out);
        }
      }
      wrap.append(box);
    }
  }
}

// Made-up keys for this local prototype (fixtures/demo-keys.json); they open nothing anywhere else.
const DEMO_KEYS = { research: "ss_demo_research_0001", commercial: "ss_demo_organisation_0001" };

main().catch((e) => {
  document.getElementById("endpoints").textContent = `Could not load the specification: ${e.message}`;
});
