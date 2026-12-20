(() => {
  "use strict";
  const $ = id => document.getElementById(id);
  const data = window.zoneStudy;
  if (!data) {
    $("waiting").firstChild.textContent="The data file could not be loaded. ";
    return;
  }
  const keys = Object.keys(data.days);
  const names = {hold:"Keep", replace:"Replace", system:"System trigger", gross:"Gross trigger", local:"Zone decisions"};
  const labels = list => list.map(key => names[key]).join(" / ");
  const number = (n, decimals = 2) => Number(n).toFixed(decimals);
  const clock = n => String(n).padStart(2,"0") + ":30";
  const option = (id, title, value) => $(id).add(new Option(title, value));
  const percent = q => {
    const [a,b=1] = q.split("/").map(Number);
    return number(100*a/b,2) + "%";
  };
  const addRow = (target, values, leading = false) => {
    const tr = $(target).insertRow();
    const th = document.createElement("th");
    th.scope = "row";
    th.textContent = values[0];
    tr.append(th);
    values.slice(1).forEach(v => tr.insertCell().textContent = v);
    if (leading) tr.className = "best";
  };
  function day() {
    const key = $("day").value, d = data.days[key];
    for (const stat of ["net","gross"]) {
      $(stat).textContent = number(d[stat]) + "%";
      $(stat+"-action").textContent = d[stat] >= 1 ? "Update" : "Keep";
    }
    const summary = d.hourly.map((row,i) => {
      const positive = row.filter(v=>v>0).reduce((a,b)=>a+b,0);
      const negative = row.filter(v=>v<0).reduce((a,b)=>a-b,0);
      const total = positive+negative, signed = positive-negative;
      return {hour:String(i).padStart(2,"0")+":00",positive,negative,total,signed,hidden:total-Math.abs(signed)};
    });
    const scale = 2000; // Fixed across dates so the bar heights remain comparable.
    $("bars").replaceChildren();
    $("hours").replaceChildren();
    $("caption").textContent = "December " + key.slice(-2) + " · Central time · MW. Down shows the size of the decrease.";
    summary.forEach(({hour,positive,negative,total,signed,hidden},i)=>{
      const col = document.createElement("span");
      const solid = document.createElement("b");
      const stripe = document.createElement("i");
      solid.style.height = Math.abs(signed)*100/scale+"%";
      stripe.style.height = Math.max(0,hidden)*100/scale+"%";
      col.append(solid,stripe);
      if(i%3===0) {
        const tick = document.createElement("em");
        tick.textContent=hour.slice(0,2);
        col.append(tick);
      }
      $("bars").append(col);
      addRow("hours",[hour,...[positive,negative,signed,total].map(v=>number(v,1))]);
    });
    const peak=summary.reduce((a,b)=>a.hidden>b.hidden?a:b);
    $("peak").textContent = "The largest offset came at "+peak.hour+" Central. Changes of "+
       number(peak.positive,1)+" MW up and "+number(peak.negative,1)+" MW down left a net "+
       (peak.signed<0?"decrease":"increase")+" of "+number(Math.abs(peak.signed),1)+" MW.";
  }
  function score() {
    const i=Number($("early").value), j=Number($("late").value), w=Number($("blend").value);
    $("share").value=w+"%";
    $("blend").setAttribute("aria-valuetext", w+"% local, "+(100-w)+"% system");
    const d=data.clocks.find(r=>r.hours[0]===i&&r.hours[1]===j);
    const frac=x=>{
      const [n,b=1n]=x.split("/").map(v=>BigInt(v));
      const diff=BigInt(w)*b-100n*n;
      return diff<0n?-1:diff>0n?1:0;
    };
    const part=d.frontier.find(b=>frac(b.start)>=0&&frac(b.end)<=0);
    const winners=frac(part.start)===0?part.at_start:frac(part.end)===0?part.at_end:part.leaders;
    $("scores").replaceChildren();
    for (const [key,[s,z]] of Object.entries(d.loss)) {
      addRow("scores",[names[key],number(s,4),number(z,4),number(s+(z-s)*w/100,4)],winners.includes(key));
    }
    $("decision").textContent=(winners.length>1?"Tied at the lowest loss":"Lowest loss")+" — "+labels(winners)+
        ". The system and gross triggers disagree on "+d.different+" of 6 days.";
    $("switches").textContent=d.frontier.length===1?"The same rule or tied group leads throughout the interior of the weight range.":
       "Leaders as the local weight rises from 0% to 100% — "+d.frontier.map((p,idx)=>(idx?percent(p.start)+" → ":"")+labels(p.leaders)).join(" · ")+
       ". At each switch the adjacent rules tie. Cutoffs are rounded.";
  }
  function restore() {
    const q=new URLSearchParams(location.search);
    $("day").value=keys.includes(q.get("day"))?q.get("day"):keys[keys.length-1];
    const i=Number(q.get("early")),j=Number(q.get("late")),w=Number(q.get("local"));
    const valid=q.has("early")&&q.has("late")&&Number.isInteger(i)&&Number.isInteger(j)&&i>=0&&i<j&&j<24;
    $("early").value=valid?i:data.early;
    $("late").value=valid?j:data.late;
    $("blend").value=Number.isInteger(w)&&w>=0&&w<=100?w:0;
    day();score();
  }
  function save() {
    const u=new URL(location.href);
    for(const id of ["day","early","late","blend"])u.searchParams.set(id==="blend"?"local":id,$(id).value);
    history.replaceState(null,"",u);
  }
  for (let i=0;i<24;i++) {
    if(i<23)option("early",clock(i),i);
    if(i>0)option("late",clock(i),i);
  }
  for(const d of keys)option("day","Dec "+d.slice(-2)+", 2026",d);
  for (const id of ["early","late"]) $(id).onchange=()=>{
    const i=Number($("early").value),j=Number($("late").value);
    if(i>=j) {
      if(id==="early")$("late").value=i+1;
      else $("early").value=j-1;
    }
    score();save();
  };
  $("blend").oninput=()=>{score();save()};
  $("day").onchange=()=>{day();save()};
  $("reset").onclick=()=>{
    $("early").value=data.early;$("late").value=data.late;$("blend").value=0;
    score();save();
  };
  window.addEventListener("popstate",restore);
  restore();
  $("study").hidden=false;
  $("waiting").hidden=true;
})();
