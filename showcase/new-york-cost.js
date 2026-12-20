// The embedded subset keeps this comparison usable on a downloaded page.
// Regenerate from nyiso/revision.json. The repository test checks every displayed input.
(() => {
  const data = {"british_gate":{"changed_days_among_scored":128,"error_pct":2.6889886,"loss_pct":2.7579137,"movement_pct":0.6892518},"fitted":{"changed_days_among_scored":326,"error_pct":2.6730551,"loss_pct":2.7764783,"movement_pct":1.0342319},"full":{"changed_days_among_scored":326,"error_pct":2.6730551,"loss_pct":2.7764783,"movement_pct":1.0342319},"half":{"changed_days_among_scored":326,"error_pct":2.7423982,"loss_pct":2.7941098,"movement_pct":0.5171159},"hold":{"changed_days_among_scored":0,"error_pct":2.9195222,"loss_pct":2.9195222,"movement_pct":0},"local_gate":{"changed_days_among_scored":315,"error_pct":2.6722175,"loss_pct":2.7748986,"movement_pct":1.0268119}};
  const section = document.getElementById('new-york-cost');
  const control = section.querySelector('select');
  const columns = [...section.querySelectorAll('thead th')].map(x => x.textContent);
  const body = section.querySelector('tbody');
  function setRows(rows, summary) {
    const nodes = rows.map(row => {
      const line = document.createElement('tr');
      row.forEach((text, i) => {
        const cell = document.createElement(i ? 'td' : 'th');
        if (i) cell.dataset.name = columns[i];
        else cell.scope = 'row';
        cell.textContent = text;
        line.append(cell);
      });
      return line;
    });
    body.replaceChildren(...nodes);
    section.querySelector('[role="status"]').textContent = summary;
  }
  function render() {
    const key = control.value;
    const price = Number(key) / 100;
    const names = {full:'Full update', hold:'Keep prior plan', half:'Half update',
      fitted:'New York fit', local_gate:'New York threshold', british_gate:'British threshold'};
    const percent = n => n.toFixed(4) + '%';
    const ranked = Object.entries(data).map(([name,r]) =>
      [names[name], r.changed_days_among_scored, r.error_pct, r.movement_pct,
       r.error_pct + price*r.movement_pct]).sort((a,b) => a[4]-b[4]);
    const best = ranked.filter(x => x[4] === ranked[0][4]).map(x => x[0]);
    setRows(ranked.map(row => [row[0],row[1],...row.slice(2).map(percent)]),
      'Lowest observed loss at ' + price.toFixed(2) + ' · ' + best.join(' and ') +
      ' (' + percent(ranked[0][4]) + ').');

  }
  control.addEventListener('change', render);
  render();
  document.getElementById('new-york-cost-picker').hidden = false;
  document.getElementById('new-york-cost-results').hidden = false;
})();
