const {test} = require("node:test");
const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const {join} = require("node:path");
const {compareCalendars} = require("../showcase/alignment.js");
const report = require("../showcase/alignment.json");
const archive = require("../transfer/results.json");

test("all six methods use matched test blocks across all 1,176 cells", () => {
  const original = new Map(archive.grid.map(r=>[[r.region,r.lag,r.phase].join("/"),r]));
  assert.equal(report.grid.length,1176);
  for (const cell of report.grid) {
    const {region,lag,phase} = cell;
    const saved = original.get([region,lag,phase].join("/"));
    assert.equal(cell.blocks, saved.blocks);
    for (let method=0;method<6;method++) {
      const v = compareCalendars(report,region,String(lag),method,String(phase));
      assert.deepEqual(v.old,saved.stats[method]);
      assert.deepEqual(v.aligned,cell.aligned[method]);
      assert.ok(v.scope.includes("January " + (phase+1) + ", 2025"));
      assert.ok(v.scope.includes("gap, " + (phase<4?3:31) + " days"));
    }
  }
});

test("group and region summaries preserve every calendar and method", () => {
  let count=0;
  for (const [area,entries] of Object.entries(report.panels)) {
    for (const [lag,cell] of Object.entries(entries)) {
      for (let m=0;m<6;m++) {
        const v=compareCalendars(report,area,lag,m,"all");
        assert.deepEqual(v.old,cell.archive[m]);
        assert.deepEqual(v.aligned,cell.aligned[m]);
        assert.ok(v.note.includes(cell.lowest_score.aligned));
        count++;
      }
    }
  }
  assert.equal(count,288);
  assert.match(compareCalendars(report,"SWPP","28",5,"all").note,/Shifted to Envelope/);
});

test("static summary and keyboard-select defaults match the release", () => {
  const html=readFileSync(join(__dirname,"../showcase/transfer.html"),"utf8");
  const view=compareCalendars(report,"Unseen","28",2,"all");
  for (const text of [view.scope,view.shift,view.note]) assert.ok(html.includes(text));
  for (const [tag,[cov,width,score]] of [["old",view.old],["new",view.aligned]]) {
    assert.ok(html.includes('id="'+tag+'-coverage">'+(100*cov).toFixed(2)+'%'));
    assert.ok(html.includes('id="'+tag+'-score">'+score.toFixed(3)));
    assert.ok(html.includes('id="'+tag+'-width">'+width.toFixed(3)));
  }
  for (const args of [["Original","28",2,"0"],["SWPP","0",2,"28"],
    ["__proto__","0",2,"all"],["SWPP","15",2,"all"],["PJM","0",10,"all"]]) {
    assert.throws(()=>compareCalendars(report,...args));
  }
});
