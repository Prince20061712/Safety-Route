const test = require("node:test");
const assert = require("node:assert/strict");
const {nearbyReports} = require("../frontend/js/offline.js");
const {routes} = require("../api/road_examples.json");
const {reports} = require("../api/media_reports.json");

test("nearest segment, repeated points, 500 m cutoff and endpoint clamping", () => {
  const line = [[19,72.8],[19,72.8],[19,72.84]];
  const point = (meters,longitude=72.82)=>({latitude:19+meters/111195,longitude});
  const hits = nearbyReports(line,[point(501),point(499),point(0,72.86),point(20)]);
  assert.deepEqual(hits.map(hit=>Math.round(hit.meters)),[20,499]);
});

test("only nearby media reports appear, nearest first", () => {
  const match = pair=>nearbyReports(routes[pair][0].vertices,reports).map(hit=>hit.report.location);
  assert.deepEqual(match("Bandra West, Mumbai|Juhu Beach, Mumbai"),[]);
  assert.deepEqual(match("Andheri West, Mumbai|Borivali West, Mumbai"),["Jogeshwari","Borivali","Borivli"]);
});

test("saved car previews match the source reports and available alternatives", () => {
  const powai = routes["BKC, Mumbai|Powai Hiranandani, Mumbai"];
  assert.deepEqual(powai.map(r=>nearbyReports(r.vertices,reports).length),[1,2,2]);
  const first = pair=>nearbyReports(routes[pair][0].vertices,reports)[0].report;
  const a = first("Andheri West, Mumbai|Borivali West, Mumbai");
  assert.deepEqual([a.date,a.collision_type],["2023-01-03","Hit From Back"]);
  const b = first("BKC, Mumbai|Powai Hiranandani, Mumbai");
  assert.deepEqual([b.location,b.date,b.severity],["Powai","2022-01-16","fatal"]);
});

test("reselecting Andheri–Borivali C restores seven nearby reports after Hide", () => {
  const {reportsOnSelection} = require("../frontend/js/offline.js");
  const route = routes["Andheri West, Mumbai|Borivali West, Mumbai"][2];
  assert.equal(reportsOnSelection("hidden"), "nearby");
  assert.equal(reportsOnSelection("nearby"), "nearby");
  assert.equal(reportsOnSelection("all"), "all");
  assert.equal(nearbyReports(route.vertices,reports).length, 7);
});
