"use strict";
const get = id => document.getElementById(id);
function element(tag, text, cls=""){
  const node=document.createElement(tag); node.textContent=text; node.className=cls;return node;
}
function matrix(data){
  const grid=get("matrix");
  grid.append(element("span",""));data.regions.forEach(r=>grid.append(element("span",r,"axis")));
  data.regions.forEach((r,i)=>{
    grid.append(element("span",r,"axis side"));
    data.regions.forEach((s,j)=>{
      const x=data.correlation[i][j],btn=element("button",x.toFixed(2));
      btn.style.backgroundColor=x < 0 ? "hsl(19 35% "+(18+Math.min(1,Math.abs(x))*22)+"%)" : "hsl(168 40% "+(14+x*21)+"%)";
      btn.setAttribute("aria-label",btn.textContent+", correlation between "+r+" and "+s);
      btn.setAttribute("aria-pressed","false");
      btn.addEventListener("click",()=>{grid.querySelectorAll("button").forEach(b=>b.setAttribute("aria-pressed","false"));btn.setAttribute("aria-pressed","true");get("pair").textContent=r+" × "+s+" · correlation "+x.toFixed(3);});
      grid.append(btn);
    });
  });
  grid.querySelectorAll("button")[1].click();
}
function intervals(data){
 const r=data.intervals.find(x=>x.window===Number(get("window").value)&&x.period===get("period").value);
 get("estimate").textContent=r.estimate.toFixed(2);
 const holder=get("ranges");holder.replaceChildren();
 // Every scenario uses the same −7 to −2 percentage-point axis.
 const percent=x=>(x+7)*20+"%";
 for(const [label,stem] of [["Regional covariance","joint"],["Independent regions","diagonal"]]){
  const low=r[stem+"_low"],high=r[stem+"_high"], box=element("div","","range"),scale=element("div","","scale");
  const bar=element("span","","bar "+stem),center=element("span","","center");
  bar.style.left=percent(low);bar.style.width=(high-low)*20+"%";center.style.left=percent(r.estimate);
  scale.append(bar,center);box.append(element("strong",label),scale,element("small",low.toFixed(2)+" to "+high.toFixed(2)+" pp"));holder.append(box);
 }
 get("denominator").textContent=r.windows+" complete windows · "+r.days+" shared dates · 95% working intervals";
}
fetch("regional.json").then(r=>{if(!r.ok)throw Error();return r.json()}).then(d=>{matrix(d);intervals(d);document.querySelectorAll("select").forEach(s=>s.addEventListener("change",()=>intervals(d)));}).catch(()=>get("denominator").textContent="Could not load results. Open the regional comparison below.");
