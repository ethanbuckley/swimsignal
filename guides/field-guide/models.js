/* The three small models behind the Water Field Guide. Each is the least that shows the idea, not a forecast.
   They run in the page and in Node (tests/models.test.mjs). Every number that is not measured is listed on the page
   it is used on, under "What this leaves out". */
(function (root) {
  'use strict';

  /* ------------------------------------------------------------ 1. a river after rain
     An invented river that drains 50 square km. Rain falls evenly for 6 hours. Part of it runs off, and more of it does
     when the ground has less room left: runoff = rain x rain / (rain + room). The water then takes time to come down
     the valley: three equal stores, one after another. Flow becomes depth with Manning's equation in a wide channel. */
  const RAIN_HOURS = 6, RIVER_SPAN = 36, RIVER_STEP = 0.1, BANK = 1.8;
  const LAND = {
    hills: { room: { dry: 60, damp: 30, soaked: 8 }, paved: 0, store: 2.2, start: { dry: 0.6, damp: 1.5, soaked: 3 } },
    chalk: { room: { dry: 420, damp: 260, soaked: 130 }, paved: 0, store: 3.4, start: { dry: 1.2, damp: 1.8, soaked: 2.6 } },
    town: { room: { dry: 60, damp: 30, soaked: 8 }, paved: 0.5, store: 0.6, start: { dry: 0.6, damp: 1.2, soaked: 2 } }
  };
  const runoffTotal = (rain, room, paved) => paved * 0.9 * rain + (1 - paved) * (rain <= 0 ? 0 : rain * rain / (rain + room));
  const depthOf = flow => {
    const h = Math.pow(flow / 14.6, 0.6);                 // 12 m wide, slope 3 in 1,000, roughness 0.045
    return h <= BANK ? h : BANK + (h - BANK) * 0.45;      // over the bank it spreads out, so it rises more slowly
  };
  function river({ rain, wet, land }) {
    const L = LAND[land], room = L.room[wet], base = L.start[wet], n = Math.round(RIVER_SPAN / RIVER_STEP);
    const s = [0, 0, 0], out = []; let fell = 0, ran = 0, peak = 0;
    for (let i = 0; i <= n; i++) {
      const t = i * RIVER_STEP, flow = base + s[2] / L.store * 13.9;   // 1 mm an hour off 50 square km is 13.9 cubic m a second
      out.push({ t, flow, depth: depthOf(flow), fell, ran, raining: rain > 0 && t < RAIN_HOURS - 1e-9 });
      if (flow > out[peak].flow + 1e-9) peak = i;
      const now = Math.min(rain, rain * (t + RIVER_STEP) / RAIN_HOURS), off = runoffTotal(now, room, L.paved);
      const add = off - ran; fell = now; ran = off;
      const a = s[0] / L.store * RIVER_STEP, b = s[1] / L.store * RIVER_STEP, c = s[2] / L.store * RIVER_STEP;
      s[0] += add - a; s[1] += a - b; s[2] += b - c;
    }
    return { steps: out, start: out[0].depth, peak: out[peak], ran: runoffTotal(rain, room, L.paved), room };
  }

  /* ------------------------------------------------------------ 2. a sewer that takes the rain as well
     An invented town of 10,000 people with 40 hectares of roof and road. Its pipe carries on to the works what Formula A
     allows: the everyday flow plus 1,360 litres a person a day. The rest fills the tank, if there is one, then spills. */
  const PEOPLE = 10000, SEWAGE = 25, PASS = SEWAGE + 1360 * PEOPLE / 86400, HARD = 40, SEWER_SPAN = 12, SEWER_STEP = 0.05;
  const SEWAGE_ECOLI = [1e6, 2e7];                        // in 100 ml of untreated sewage: the averages that studies report lie between these (src/sources.mjs)
  function sewer({ rate, hours, share, tank }) {
    const n = Math.round(SEWER_SPAN / SEWER_STEP), out = [], sec = SEWER_STEP * 3600 / 1000;   // litres a second to cubic m a step
    let road = 0, held = 0, heldSewage = 0, spilled = 0, spilledSewage = 0, first = null, last = null;
    for (let i = 0; i <= n; i++) {
      const t = i * SEWER_STEP, raining = rate > 0 && t < hours - 1e-9;
      const drain = raining ? rate * HARD * 1e4 / 1000 * 0.8 / 3.6 * share : 0;                // litres a second off the roofs and roads
      road += (drain - road) * SEWER_STEP / 0.4; if (road < 0.05) road = 0;
      const flow = SEWAGE + road, sewage = SEWAGE / flow; let over = Math.max(0, flow - PASS), spill = 0;
      if (over > 0) {
        const into = Math.min(tank - held, over * sec); held += into; heldSewage += into * sewage;
        const rest = over * sec - into; if (rest > 1e-9) { spill = rest / sec; spilled += rest; spilledSewage += rest * sewage; if (first === null) first = t; last = t; }
      } else if (held > 0) { const back = Math.min(held, (PASS - flow) * sec); heldSewage *= 1 - back / held; held -= back; }
      out.push({ t, raining, rain: road, flow, sewage, held, spill, spilled });
    }
    return { steps: out, spilled, first, last, sewage: spilled ? spilledSewage / spilled : 0, pass: PASS };
  }
  const ecoli = (sewage, river) => SEWAGE_ECOLI.map(e => e * sewage / (1 + river));   // [least, most]

  /* ------------------------------------------------------------ 3. a deep lake through the year
     Surface figures, May to September: the middle of the Environment Agency's readings in Windermere's south basin, 2000 to
     2025. Everything else, and all the depths, are drawn to the usual shape of a deep lake, not measured. */
  const LAKE_DEPTH = 40;
  //              Jan  Feb  Mar  Apr  May   Jun   Jul   Aug   Sep    Oct   Nov   Dec
  const TOP    = [5.8, 5,   5.6, 8.3, 12.7, 16.2, 18.3, 18.3, 16.75, 13,   10,   7.5];
  const BOTTOM = [5.8, 5,   5.5, 6,   6.4,  6.6,  6.8,  7,    7.1,   7.3,  8.8,  7.5];
  const WARM   = [0,   0,   0,   6,   5,    6,    7,    9,    12,    17,   26,   0];      // how far down the warm layer goes, m
  const SUN    = [0,   0,   0.4, 1.2, 2,    2.5,  2.6,  2.3,  1.4,   0.5,  0,    0];      // extra warmth in the top metre on a still, sunny day
  const layered = (m, z) => { if (!WARM[m]) return TOP[m] + (BOTTOM[m] - TOP[m]) * z / LAKE_DEPTH;
    const w = 2.4, f = d => 1 / (1 + Math.exp((d - WARM[m] - 2) / (w / 2))); return BOTTOM[m] + (TOP[m] - BOTTOM[m]) * f(z) / f(0); };
  function lake({ month, wind }) {
    if (wind === 'gale') {                                // the wind stirs the top layer into one temperature: no heat gained or lost
      const to = WARM[month] ? Math.min(LAKE_DEPTH, WARM[month] + 3) : LAKE_DEPTH; let sum = 0; const n = 400;
      for (let i = 0; i < n; i++) sum += layered(month, (i + 0.5) * to / n);
      const mixed = sum / n; return z => z <= to ? mixed : layered(month, z);
    }
    if (wind === 'still') return z => layered(month, z) + SUN[month] * Math.exp(-z / 0.7);
    return z => layered(month, z);
  }
  // Kilograms in a cubic metre of fresh water (Tanaka and others, 2001). Heaviest near 4 degrees.
  const density = t => 999.97495 * (1 - Math.pow(t - 3.983035, 2) * (t + 301.797) / (522528.9 * (t + 69.34881)));

  const api = { river, RAIN_HOURS, RIVER_SPAN, RIVER_STEP, BANK, runoffTotal, LAND, sewer, SEWER_SPAN, SEWER_STEP, SEWAGE, PASS, ecoli, lake, LAKE_DEPTH, TOP, density };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.WFG = api;
})(this);
