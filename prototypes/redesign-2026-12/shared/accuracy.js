/* A frozen copy of part of the live site's accuracy data (data/verification.json, its "live" scoring), read on
 * 16 December 2026 at 11:59 UTC from swimsignal.co.uk, for the prototype's accuracy page. Counts only: every rate
 * on the page is worked out from them. Rows are [hits, misses, false alarms, quiet and correct] for warnings at
 * the High level (a modelled spill chance of 0.4 or more) against whether the overflow then spilled that day.
 * reliability: [forecasts, mean forecast chance, share that spilled], in tenths of the chance.
 * Prototype only: production reads the build's own file. */
window.SS_ACC = {
  read: '2026-12-16T11:59:25Z', from: '2026-09-29', to: '2026-12-15', days: 50, n: 264492,
  all: [3812, 9132, 4217, 247331],
  lead: [[1084, 1630, 1122, 52163], [915, 1607, 983, 49799], [832, 1644, 804, 48639], [596, 2009, 655, 48467], [385, 2242, 653, 48263]],
  company: [['United Utilities', 1484, 2041, 1473, 26850], ['Wessex Water', 792, 1354, 842, 55808], ['Yorkshire Water', 307, 1285, 364, 25781],
    ['Southern Water', 331, 838, 203, 16647], ['Anglian Water', 69, 1091, 121, 35264], ['Thames Water', 298, 832, 726, 42146],
    ['South West Water', 395, 612, 248, 4971], ['Severn Trent Water', 90, 880, 218, 36431], ['Northumbrian Water', 46, 199, 22, 3433]],
  reliability: [[226881, 0.0161, 0.0192], [17467, 0.1417, 0.1194], [7841, 0.2429, 0.1951], [4274, 0.347, 0.2721], [2436, 0.4453, 0.3469],
    [1894, 0.5487, 0.4483], [1701, 0.6498, 0.5009], [1295, 0.7506, 0.6023], [692, 0.8276, 0.6951], [11, 0.9198, 0.4545]],
};
