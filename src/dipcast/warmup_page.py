"""warm-up/: "When will my water warm up?" For a river or lake place and a temperature, the usual year from samples and,
where a check allows it, the range of dates in which the water has usually first reached that temperature. It forecasts
nothing. The only live figure is the build's own water reading, where a place has one (results[].water_temp).

The data file (warmup.json) is made in the private research repository; it says which temperatures may carry dates.
Written only with DIPCAST_WARMUP=1 (switches.toml).
"""

from __future__ import annotations

import json
from html import escape
from pathlib import Path

FOLDER = "warm-up"
DATA = Path(__file__).with_name("warmup.json")
TITLE = "When will my water warm up?"
DESCRIPTION = "How warm a river or lake swim spot usually is through the year, and when it has usually reached a temperature."

CSS = """
  .wu label, .wu .wu-l { display:block; font-weight:600; margin:14px 0 6px; }
  .wu select { width:100%; max-width:560px; min-height:48px; font:inherit; color:inherit; background:var(--card); border:1px solid var(--line); border-radius:var(--radius); padding:10px; }
  .wu-temps { display:grid; grid-template-columns:repeat(6, minmax(0, 1fr)); gap:6px; max-width:560px; }
  .wu-temps button { font:inherit; color:inherit; min-height:48px; padding:0; white-space:nowrap; background:var(--card); border:1px solid var(--line); border-radius:var(--radius); cursor:pointer; }
  .wu-temps button[aria-pressed=true] { border-color:var(--link); box-shadow:inset 0 0 0 2px var(--link); font-weight:700; }
  .wu-card { background:var(--card); border:1px solid var(--line); border-radius:var(--radius); padding:16px; margin:16px 0 0; }
  .wu-card p { margin:0; }
  main.doc .wu-card .wu-big { font-size:var(--fs-level); font-weight:700; line-height:1.15; margin:4px 0 8px; text-wrap:balance; }
  .wu-card .wu-miss { border-top:1px solid var(--line); margin-top:14px; padding-top:14px; }
  .wu-years { display:flex; flex-wrap:wrap; gap:4px; margin:0 0 8px; }
  .wu-years i { width:12px; height:12px; border-radius:50%; border:2px solid var(--link); box-sizing:border-box; }
  .wu-years i.on { background:var(--link); }
  .wu-note { font-size:var(--fs-note); color:var(--muted); }
  #wu-out > .wu-note { margin:10px 0 0; }
  .wu svg.wu-chart { width:100%; display:block; margin-top:16px; touch-action:pan-y; }
  .wu svg.wu-chart text { fill:var(--muted); font-size:var(--fs-meta); }
  .wu-key { display:flex; flex-wrap:wrap; gap:4px 16px; font-size:var(--fs-meta); color:var(--muted); }
  .wu-key svg { display:inline-block; width:16px; height:10px; margin:0 6px 0 0; }
  .wu details { margin-top:16px; }
  .wu summary { min-height:44px; cursor:pointer; font-weight:600; }
"""

SCRIPT = r"""
(()=>{
const D=JSON.parse(document.getElementById('wu-data').textContent), $=s=>document.querySelector(s), sel=$('#wu-place'), out=$('#wu-out');
const day=n=>new Date(Date.UTC(2027,0,n)).toLocaleDateString('en-GB',{day:'numeric',month:'long',timeZone:'UTC'});
const ofYear=iso=>{const w=new Date(iso);return Math.floor((w-Date.UTC(w.getUTCFullYear(),0,0))/864e5);};
const at=(line,d)=>{const w=D.weeks;if(d<=w[0])return line[0];for(let i=1;i<w.length;i++)if(d<=w[i])return line[i-1]+(line[i]-line[i-1])*(d-w[i-1])/(w[i]-w[i-1]);return line[line.length-1];};
const cross=(line,T)=>{for(let d=32;d<=273;d++)if(at(line,d)>=T)return d;return null;};
const el=(tag,text,cls)=>{const e=document.createElement(tag);e.textContent=text;if(cls)e.className=cls;return e;};
const dated=p=>p.source==='measured'&&D.allowed[p.kind].includes(T);
let T=15;
const wanted=new URLSearchParams(location.search).get('place');
for(const [pick,label] of [[p=>p.source==='measured'&&p.kind==='river','Rivers, with dates'],[p=>p.source==='measured'&&p.kind==='lake','Lakes, no dates yet'],
    [p=>p.source==='part','Too few samples for dates'],[p=>p.source==='estimated','No samples, estimate only']]){
  const g=document.createElement('optgroup');g.label=label;
  for(const p of D.places.filter(pick))g.append(new Option(p.name,p.id));sel.append(g);}
const first=D.places.find(p=>p.id===wanted)||D.places.find(p=>p.source==='measured'&&p.kind==='river'&&cross(p.low,15)!==null);
if(first)sel.value=first.id;
for(const t of [10,12,14,15,16,18]){const b=document.createElement('button');b.type='button';b.textContent=t+'°';b.setAttribute('aria-label',t+' degrees Celsius');b.dataset.t=t;b.onclick=()=>{T=t;draw();};$('.wu-temps').append(b);}
sel.onchange=draw;
function span(p){
  if(!dated(p))return null;
  const a=cross(p.high,T);
  return a===null?null:[a,cross(p.low,T)];
}
function answer(p,card){
  const say=(label,big,more)=>{card.append(el('p',label,'wu-note'),el('p',big,'wu-big'));if(more)card.append(el('p',more));};
  if(p.source==='part')return say(p.name,'No dates here','There are samples here, but not enough through the year. The line below is an estimate adjusted to fit them.');
  if(p.source==='estimated')return say(p.name,'No dates here','There are no samples from this water. The line below is an estimate from the local air temperature and the time of year.');
  if(!dated(p))return say(p.name,'No dates for lakes','To check lake dates we need daily records from more than one lake in later years. We have them for Windermere only. Lakes differ too much in depth and wind to borrow the river result.');
  const a=cross(p.high,T), m=cross(p.mid,T), z=cross(p.low,T);
  if(a===null)return say(`${T} °C here`,'No date to give',`Samples here have rarely been as warm as ${T} °C.`);
  if(m===null)return say(`${T} °C here`,`From about ${day(a)}, if at all`,`The usual line stays below ${T} °C. Only the warmer samples reach it.`);
  if(z===null)return say(`First ${T} °C here, usually`,`From ${day(a)}`,'The cooler end of past samples never reaches it, so there is no latest date.');
  say(`First ${T} °C here, usually`,`${day(a)} to ${day(z)}`,'This comes from past years. It is not a forecast, and we cannot name the day.');
}
function missed(p,card){
  if(!p.seen)return;
  const [n,by]=p.seen, k=by[T], box=el('div','','wu-miss'), row=el('div','','wu-years');
  row.setAttribute('aria-hidden','true');
  for(let i=0;i<n;i++)row.append(el('i','',i<k?'on':''));
  box.append(row,el('p',`Samples here found ${T} °C or warmer in ${k} of ${n} summers.`));
  if(k<n)box.append(el('p','The other summers may have reached it between visits. We cannot yet give a reliable chance of missing it.','wu-note'));
  else box.append(el('p','That is a count of past summers, not a promise about the next one.','wu-note'));
  card.append(box);
}
function chart(p,holder){
  holder.textContent='';
  const W=Math.max(280,Math.round(holder.clientWidth)),H=220,L=30,B=20,days=[];for(let d=1;d<=365;d+=3)days.push(d);
  const max=Math.ceil(Math.max(20,...p.high,...p.dots.map(d=>d[1]))/5)*5;
  const x=d=>L+(d-1)/364*(W-L-6), y=v=>8+(max-v)/max*(H-8-B);
  const ns='http://www.w3.org/2000/svg', svg=document.createElementNS(ns,'svg');
  svg.setAttribute('class','wu-chart');svg.setAttribute('viewBox',`0 0 ${W} ${H}`);svg.setAttribute('height',H);svg.setAttribute('role','img');svg.setAttribute('aria-label',`Water temperature through the year at ${p.name}`);
  const add=(tag,o,t)=>{const e=document.createElementNS(ns,tag);for(const k in o)e.setAttribute(k,o[k]);if(t)e.textContent=t;svg.append(e);return e;};
  const s=span(p);
  if(s)add('rect',{x:x(s[0]),y:8,width:Math.max(2,x(s[1]??273)-x(s[0])),height:H-8-B,fill:'var(--link)','fill-opacity':.1});
  for(let v=0;v<=max;v+=5){add('line',{x1:L,x2:W-6,y1:y(v),y2:y(v),stroke:'var(--line)'});add('text',{x:0,y:y(v)+4},v+'°');}
  [['Jan',1],['Mar',60],['May',121],['Jul',182],['Sep',244],['Nov',305]].forEach(([n,d])=>add('text',{x:x(d),y:H-4},n));
  const path=line=>days.map(d=>x(d).toFixed(1)+','+y(at(line,d)).toFixed(1));
  add('polygon',{points:[...path(p.high),...path(p.low).reverse()].join(' '),fill:'var(--link)','fill-opacity':.18});
  for(const [d,v] of p.dots)add('circle',{cx:x(d),cy:y(v),r:1.8,fill:'currentColor','fill-opacity':.45});
  add('polyline',{points:path(p.mid).join(' '),fill:'none',stroke:'var(--link)','stroke-width':2.5,'stroke-dasharray':p.source==='measured'?'none':'7 5'});
  add('line',{x1:L,x2:W-6,y1:y(T),y2:y(T),stroke:'currentColor','stroke-dasharray':'2 4'});
  const n=D.now[p.id];
  if(n)add('path',{d:`M${x(ofYear(n.at))-2} ${y(n.c)-7}l7 7-7 7-7-7Z`,fill:'currentColor',stroke:'var(--card)','stroke-width':2});
  const rule=add('line',{y1:8,y2:H-B,stroke:'var(--muted)',visibility:'hidden'}), read=el('p','Touch the chart to read a date.','wu-note');
  let cur=196;
  const show=()=>{rule.setAttribute('x1',x(cur));rule.setAttribute('x2',x(cur));rule.setAttribute('visibility','visible');
    read.textContent=`${day(cur)}: usually ${at(p.mid,cur).toFixed(1)} °C, likely ${at(p.low,cur).toFixed(1)} to ${at(p.high,cur).toFixed(1)} °C.`;};
  svg.setAttribute('tabindex','0');
  svg.onkeydown=e=>{const k={ArrowLeft:-7,ArrowRight:7}[e.key];if(!k)return;e.preventDefault();cur=Math.max(1,Math.min(365,cur+k));show();};
  svg.onpointermove=svg.onpointerdown=e=>{const r=svg.getBoundingClientRect();cur=Math.max(1,Math.min(365,Math.round(((e.clientX-r.left)/r.width*W-L)/(W-L-6)*364+1)));show();};
  const key=el('p','','wu-key'), item=(shape,text)=>{const k=el('span','');k.innerHTML=`<svg viewBox="0 0 16 10" aria-hidden="true">${shape}</svg>`;k.append(text);key.append(k);};
  if(p.dots.length)item('<circle cx="8" cy="5" r="3" fill="currentColor"/>','Measured sample');
  if(n)item('<path d="M8 0l5 5-5 5-5-5Z" fill="currentColor"/>','Latest sensor reading');
  item(`<path d="M0 5h16" stroke="var(--link)" stroke-width="3"${p.source==='measured'?'':' stroke-dasharray="5 3"'}/>`,p.source==='measured'?'Usual year, from samples':'Estimate');
  item('<rect width="16" height="10" fill="var(--link)" fill-opacity=".3"/>','Likely spread');
  if(s)item('<rect x="3" width="10" height="10" fill="var(--link)" fill-opacity=".15" stroke="var(--link)" stroke-opacity=".3"/>','Your date range');
  holder.append(svg,key,read);
}
let redraw=()=>{};
function draw(){
  const p=D.places.find(x=>x.id===sel.value);out.textContent='';
  for(const b of document.querySelectorAll('.wu-temps button'))b.setAttribute('aria-pressed',+b.dataset.t===T);
  const card=el('div','','wu-card');answer(p,card);missed(p,card);out.append(card);
  out.append(el('p','Temperature does not tell you a swim is safe. Check warnings and pollution on the day.','wu-note'));
  const holder=el('div','');out.append(holder);redraw=()=>chart(p,holder);redraw();
  const n=D.now[p.id];
  if(n)out.append(el('p',`Sensor reading: ${n.c.toFixed(1)} °C ${n.where}, ${new Date(n.at).toLocaleDateString('en-GB',{day:'numeric',month:'long',timeZone:'Europe/London'})}. It may differ from the water where you swim.`));
  out.append(el('p',p.samples?`Built from ${p.samples} sampling days here${p.years?`, ${p.years[0]} to ${p.years[1]}`:''}.`:'No sampling days here.','wu-note'));
  const a=$('#wu-link');a.href=`../spot/${p.id}.html`;a.textContent=`Today at ${p.name}`;
}
let width=innerWidth;
addEventListener('resize',()=>{if(innerWidth!==width){width=innerWidth;redraw();}});
draw();
})();
"""


def readings(results: list[dict]) -> dict:
    return {s["id"]: {"c": w["temp_c"], "at": w["observed_at"], "where": w["where"]}
            for s in results if (w := s.get("water_temp"))}


def body(results: list[dict], data: dict) -> str:
    """The page's <main>. Addresses are relative to warm-up/."""
    places = data["places"]
    dated = [p for p in places if p["source"] == "measured" and p["kind"] == "river"]
    groups = [("Lakes: no dates until we can check them", [p["name"] for p in places if p["source"] == "measured" and p["kind"] == "lake"]),
              ("Too few samples through the year", [p["name"] for p in places if p["source"] == "part"]),
              ("No samples: estimated line only", [p["name"] for p in places if p["source"] == "estimated"]),
              ("No usual year at all", [f'{x["name"]} ({x["why"]})' for x in data["none"]])]
    undated = "".join(f"<h3>{escape(h)} ({len(n)})</h3><p class=\"wu-note\">{escape('; '.join(n))}</p>" for h, n in groups if n)
    blob = json.dumps(data | {"now": readings(results)}, separators=(",", ":")).replace("<", "\\u003c")
    return "\n".join([
        f"<h1>{TITLE}</h1>",
        '<p class="lead">Pick a spot and a temperature. See when it has usually got there.</p>',
        '<noscript><p>This page needs JavaScript to draw a place.</p></noscript>',
        '<label for="wu-place">Spot</label><select id="wu-place"></select>',
        '<span class="wu-l" id="wu-tl">Temperature</span><div class="wu-temps" role="group" aria-labelledby="wu-tl"></div>',
        '<div id="wu-out" aria-live="polite"></div>',
        '<p><a id="wu-link" href="../spots.html">All river and lake spots</a></p>',
        "<details><summary>How we got these dates</summary>",
        "<p>The range runs from the first day the warmer edge of past samples reaches the temperature to the day the cooler edge does. "
        "We checked it by drawing that spread from samples of 2005 to 2014, then comparing it with daily sensor records from 2015 on, on four rivers. "
        "At 10 to 18 °C the first week that averaged the temperature fell inside the range in 80 to 95 of every 100 cases.</p>",
        "<p>Four rivers is a small check, and yours may differ. A warm week can run well above the usual line: about 3 °C above its summer peak at those rivers.</p>",
        "<p>Samples are taken near the surface in working hours. Beaches are not covered, because we have no usual year for the sea.</p>",
        "</details>",
        f"<details><summary>Spots without dates ({len(places) - len(dated) + len(data['none'])})</summary>{undated}</details>",
        '<p class="wu-note">Samples: Environment Agency water quality archive and UK Centre for Ecology &amp; Hydrology lake data. '
        "Contains public sector information licensed under the Open Government Licence v3.0.</p>",
        f'<script type="application/json" id="wu-data">{blob}</script>',
        f"<script>{SCRIPT}</script>",
    ])
