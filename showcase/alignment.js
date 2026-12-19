// Use the published cell for an individual offset and the equal-offset mean for a group.
function compareCalendars(data, area, delay, method, phase) {
  const group = Object.hasOwn(data.groups, area);
  if (!Object.hasOwn(data.panels, area) || !["0","28","84"].includes(delay) ||
      !Number.isInteger(method) || method < 0 || method >= data.methods.length ||
      (phase !== "all" && (group || !/^(?:[0-9]|1[0-9]|2[0-7])$/.test(phase)))) {
    throw Error("Invalid calendar selection");
  }
  const panel = phase === "all"
    ? data.panels[area][delay]
    : data.grid.find(r => r.region === area && r.phase === Number(phase) && r.lag === Number(delay));
  const old = panel.archive[method], aligned = panel.aligned[method];
  const signed = (x, digits) => (x > 0 ? "+" : "") + x.toFixed(digits).replace("-", "−");
  const scope = phase === "all"
    ? panel.cells + " region × offset pairs · " + panel.tests.toLocaleString("en-US") +
      " scored blocks. Adjacent offsets reuse days."
    : "First test block starts January " + (Number(phase) + 1) + ", 2025. " +
      panel.blocks + " scored blocks. Original gap, " + panel.gap_days + " days.";
  const coverage = (aligned[0] - old[0]) * 100;
  const score = aligned[2] - old[2];
  const size = (x, digits) => Math.abs(x).toFixed(Math.abs(x) < 10 ** -digits ? 6 : digits);
  const shift = (coverage === 0 ? "Coverage stayed the same." :
    "Coverage " + (coverage < 0 ? "fell" : "rose") + " by " + size(coverage, 2) + " percentage points.") +
    (score === 0 ? " The score stayed the same." :
     " The score " + (score < 0 ? "improved" : "worsened") + " by " + size(score, 3) + ".");
  let note;
  if (phase === "all") {
    const winners = panel.lowest_score;
    note = winners.archive === winners.aligned
      ? winners.archive + " had the lowest average score on both calendars."
      : "The lowest average score moved from " + winners.archive + " to " + winners.aligned + ".";
    if (group && method === 2) {
      const [lo, hi] = panel.omit_region_score_delta;
      note += " Omitting one region at a time, score changes ranged from " +
        signed(lo, 3) + " to " + signed(hi, 3) + ".";
    }
  } else {
    const [gain, loss] = panel.switches[method];
    note = "Blocks newly covered, " + gain + ". Blocks that lost coverage, " + loss + ".";
  }
  return {old, aligned, scope, shift, note};
}

async function loadCalendars() {
  const byId = id => document.getElementById(id);
  const ids = ["area","delay","method","phase"];
  const [area, delay, method, phase] = ids.map(byId);
  try {
    if (location.protocol === "file:") throw Error("Serve the explorer over HTTP");
    const response = await fetch("alignment.json");
    if (!response.ok) throw Error(response.status);
    const data = await response.json();
    for (const members of Object.values(data.groups)) {
      for (const grid of members) area.add(new Option(grid,grid));
    }
    method.replaceChildren(...data.methods.map((label,i) => new Option(label,String(i))));
    for (let p = 0; p < 28; p++) phase.add(new Option("Day " + p + " · Jan " + (p+1),String(p)));
    function draw() {
      phase.disabled = Object.hasOwn(data.groups,area.value);
      if (phase.disabled) phase.value = "all";
      const view = compareCalendars(data, area.value, delay.value, Number(method.value), phase.value);
      for (const [prefix, values] of [["old",view.old], ["new",view.aligned]]) {
        const [coverage,width,score] = values;
        byId(prefix+"-coverage").textContent = (100*coverage).toFixed(2)+"%";
        byId(prefix+"-bar").style.width = (100*coverage)+"%";
        byId(prefix+"-width").textContent = width.toFixed(3);
        byId(prefix+"-score").textContent = score.toFixed(3);
      }
      byId("align-count").textContent = view.scope;
      byId("align-shift").textContent = view.shift;
      byId("align-note").textContent = view.note;
      byId("phase-tip").textContent = phase.disabled
        ? "Choose one grid to inspect individual starting offsets."
        : "Day 0 starts on January 1, 2025. Each later offset moves the first test block by one day.";
    }
    function restore() {
      const saved = new URL(location.href).searchParams;
      ids.forEach((id,i) => {
        const field = byId(id), value = saved.get(id);
        field.value = [...field.options].some(o => o.value === value) ? value : ["Unseen","28","2","all"][i];
      });
      draw();
    }
    restore();
    for (const input of [area, delay, method, phase]) {
      if (input !== phase) input.disabled = false;
      input.addEventListener("change", () => {
        draw();
        const url = new URL(location.href);
        for (const key of ids) url.searchParams.set(key,byId(key).value);
        url.hash = "alignment";
        history.replaceState(null,"",url);
      });
    }
    window.addEventListener("popstate",restore);
  } catch {
    byId("phase-tip").textContent = "Showing the eight-region result. Open the live explorer to change comparisons or download all matched results below.";
  }
}
if (typeof document !== "undefined") loadCalendars();
if (typeof module !== "undefined") module.exports = {compareCalendars};
