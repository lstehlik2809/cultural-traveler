"use strict";
const $ = id=>document.getElementById(id);
const labels = ["Hierarchy & power distance","Individualism","Competition & achievement","Comfort with uncertainty","Long-term orientation","Indulgence & restraint"];
const fmt = n=>n==null?"—":n.toLocaleString("en-US",{maximumFractionDigits:0,roundingMode:"halfEven"});
const get = id=>countries.find(d=>d.iso3===id);
const option = d=>`<option value="${d.iso3}">${d.country}</option>`;
const pricePhrase = d=>{
  if(d.price==null) return "Price comparison unavailable";
  const delta=Number(fmt(d.price-100).replaceAll(",",""));
  return (Math.abs(delta)<=2?"About the same price as home":Math.abs(delta)+"% "+(delta>0?"more expensive":"cheaper")+" than home")+" ("+d.price_year+")";
};
let home,target,mode,radius,limit,rows,topTen,metric,sortBy=0,direction=1,expanded=false;
const hiddenProfiles=new Set();
$("home").innerHTML=countries.map(option).join("");
$("weights").insertAdjacentHTML("beforeend",dims.map((k,i)=>`<label>${labels[i]}<select id="${k}"><option value=".5">Less</option><option value="1" selected>Standard</option><option value="2">More</option></select></label>`).join(""));
function targets(){
  const last=$("target").value;
  $("target").innerHTML=countries.filter(d=>d.iso3!==$("home").value).map(option).join("");
  if(last && last!==$("home").value) $("target").value=last;
  else if($("home").value!=="JPN") $("target").value="JPN";
}
function reset(){
  document.querySelector("[value=twin]").checked=true;
  $("home").value="CZE";
  $("target").value="";
  targets();
  $("radius").value=2000;
  $("cost").value="1";
  $("weights").open=false;
  dims.forEach(k=>$(k).value="1");
  expanded=false;
  update();
}
function update(){
  mode=document.querySelector("input:checked").value;
  home=get($("home").value);
  target=mode==="twin"?get($("target").value):null;
  $("targetBox").hidden=!target;
  radius=+$("radius").value;
  $("r").textContent=fmt(radius)+" km";
  limit=target?Math.min(radius,km(home,target)):radius;
  const noPrice=home.price_level==null;
  $("cost").disabled=noPrice;
  const share=noPrice?1:+$("cost").value;
  $("costHelp").textContent=noPrice?"Home prices unavailable. Only culture counts.":share===1?"Household prices exclude airfare and personal travel costs.":share*100+"% culture · "+Math.round((1-share)*100)+"% affordability";
  const weights=Object.fromEntries(dims.map(k=>[k,+$(k).value]));
  rows=recommend(countries,{home,target,mode,radius,share,weights});
  topTen=rows.slice(0,10);
  metric=mode==="contrast"?"Contrast":"Similarity";
  $("count").textContent=rows.length+(rows.length===1?" candidate":" candidates");
  $("summary").textContent=target?`Which countries resemble ${target.country} but are closer to ${home.country}?`:mode==="contrast"?`Which countries differ most from ${home.country}?`:`Where might you feel most at home if you’re from ${home.country}?`;
  $("top").innerHTML=rows.slice(0,3).map((d,i)=>`<article><b><em>${i+1}</em>${d.country}</b>
    <p class="overall" title="Overall score ${d.score.toFixed(2)}"><strong>${fmt(d.score)}</strong> / 100 overall · ${metric} ${fmt(d.culture)}</p>
    <p>${fmt(d.distance)} km · ${d.coverage}/6 dimensions<br>${pricePhrase(d)}</p></article>`).join("");
  $("reach").innerHTML=`The <span>dotted line</span> marks ${fmt(limit)} km from ${home.capital}. `+(target?`Each capital must be closer than ${target.capital} (${fmt(km(home,target))} km). `:"")+"Distances are straight-line estimates between capitals.";
  $("notice").textContent=rows.length===0?(target?"No comparable destination is both in range and closer than your target. Try a more distant target or widen the radius if it is shorter than the target distance.":"No comparable country in range. Increase the radius or change your home country."):rows.length<5?"Increase the radius to see more options.":"";
  $("results").hidden=!rows.length;
  $("search").value="";
  sortBy=0;direction=1;
  hiddenProfiles.clear();layers.clear();
  fit();
  if(!rows.length)return;
  $("basis").textContent=`${metric} is measured against ${(target||home).country}. Prices are relative to ${home.country} (${home.price_year||"no price data"}). Culture data counts shared dimensions. A dash means unavailable.`;
  table();
  charts();
}
// The ranking covers every candidate. The table opens with the first ten.
const query=()=>$("search").value.trim().toLowerCase();
function ranked(all=true){
  const data=(all?rows:topTen).map((d,i)=>[i+1,d.country,d.score,d.culture,d.distance,d.price,d.price_year,d.coverage]);
  return data.filter(r=>r[1].toLowerCase().includes(query())).sort((a,b)=>{
    const x=a[sortBy],y=b[sortBy];
    return x==null||y==null?(x==null)-(y==null):direction*(x>y?1:x<y?-1:0);
  });
}
const columns=()=>["Rank","Country","Overall",metric,"Distance (km)","Price vs home (%)","Price year","Culture data"];
function table(){
  const all=expanded||!!query();
  $("rankTitle").textContent=rows.length<=10?"Destination ranking":all?`All ${rows.length} destinations`:"Top 10 destinations";
  $("all").hidden=rows.length<=10||!!query();
  $("all").textContent=expanded?"Show top 10":`Show all ${rows.length}`;
  document.querySelector("thead").innerHTML="<tr>"+columns().map((c,i)=>`<th aria-sort="${sortBy!==i?"none":direction===1?"ascending":"descending"}"><button data-col="${i}">${c}${sortBy===i?direction===1?" ↑":" ↓":""}</button></th>`).join("")+"</tr>";
  document.querySelector("tbody").innerHTML=ranked(all).map(r=>"<tr>"+r.map((v,i)=>`<td ${i===2?'title="'+v.toFixed(2)+'"':""}>${i===2?'<meter max="100" value="'+v+'"></meter>':""}${i===6?v??"—":fmt(v)}${i===7?"/6":""}</td>`).join("")+"</tr>").join("")||`<tr><td colspan="8">No match among the ${rows.length} candidates. Try a wider radius or a different kind of trip.</td></tr>`;
}
document.querySelector("thead").onclick=e=>{
  if(!e.target.matches("button"))return;
  const i=+e.target.dataset.col;
  direction=sortBy===i?-direction:1;sortBy=i;table();
  document.querySelectorAll("th button")[i].focus();
};
$("search").oninput=table;
$("all").onclick=()=>{expanded=!expanded;table()};
$("csv").onclick=()=>{
  const a=document.createElement("a");
  a.href=URL.createObjectURL(new Blob(["\ufeff"+[columns(),...ranked()].map(r=>r.map((v,i)=>'"'+(v??"")+(i===7&&typeof v==="number"?"/6":"")+'"').join(",")).join("\r\n")],{type:"text/csv"}));
  a.download="cultural-traveler.csv";a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
const coords=d=>[d.capital_lon,d.capital_lat];
function ramp(group) {
  const min=group.at(-1)?.score,max=group[0]?.score;
  const shade=d=>{
    const f=max===min ? .7 : (d.score-min)/(max-min);
    return `rgb(${250-73*f},${220-155*f},${178-153*f})`;
  };
  const key=group.length?`Overall score <span>${min.toFixed(1)} <span style="width:82px;height:10px;background:linear-gradient(90deg,${shade(group.at(-1))},${shade(group[0])})"></span> ${max.toFixed(1)}</span>`:"";
  return {shade,key};
}
const tipAttr=(str,focus=true)=>`data-tip="${str}" ${focus?'tabindex="0" role="img" aria-label="'+str+'"':""}`;
const info=d=>`${d.country} · ${d.capital}\n${fmt(d.distance)} km from home\nOverall score ${d.score.toFixed(2)}\n${metric} ${d.culture.toFixed(2)} · ${d.coverage}/6 dimensions\n${pricePhrase(d)}`;
const map=$("map").querySelector("svg");
let projection,circle,world=false;
const layers=new Set();
function setupLayer(el,id){
  el.tabIndex=0;
  el.setAttribute("role","button");
  el.title="Show or hide "+id;
  el.setAttribute("aria-pressed",!layers.has(id));
  el.onclick=()=>{if(layers.has(id))layers.delete(id);else layers.add(id);draw();document.querySelector('[data-layer="'+id+'"]').focus({preventScroll:true})};
  el.onkeydown=e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();el.click()}};
  el.dataset.layer=id;
}
function fit(global=false){
  world=global;
  circle=geo.geoCircle().center(coords(home)).radius(limit/earth*180/Math.PI).precision(3)();
  const w=map.clientWidth,h=map.clientHeight;
  if(!w||!h)return;
  projection=geo.geoNaturalEarth1().rotate([global?0:-home.capital_lon,0]);
  projection.fitExtent([[12,12],[w-12,h-12]],global?{type:"Sphere"}:circle);
  draw();
}
function draw(){
  const path=geo.geoPath(projection.clipExtent([[0,0],[map.clientWidth,map.clientHeight]]));
  const {shade,key}=ramp(rows);
  const marker=(d,i)=>{
    if(layers.has("capitals"))return "";
    const [x,y]=projection(coords(d)),rank=i<3;
    if(x<0||x>map.clientWidth||y<0||y>map.clientHeight)return "";
    return `<g transform="translate(${x},${y})"><circle r="${rank?10:4.5}" fill="${rank?"#9f4020":"#602c1c"}" stroke="white" stroke-width="1.3" ${tipAttr(info(d))}/>${rank?`<text text-anchor="middle" y="4" style="fill:white;font-weight:700">${i+1}</text>`:""}</g>`;
  };
  const pin=(d,t)=>{
    if(layers.has(t?"target":"home"))return "";
    const [x,y]=projection(coords(d));
    if(x<0||x>map.clientWidth||y<0||y>map.clientHeight)return "";
    return `<path transform="translate(${x},${y})" d="${t?"M0 -9L8 0L0 9L-8 0Z":"M0 -12L3 -4L12 -4L5 2L7 11L0 6L-7 11L-5 2L-12 -4L-3 -4Z"}" fill="${t?"#494ea0":"#004e46"}" stroke="white" stroke-width="1.6" ${tipAttr((t?"Target":"Home")+" · "+d.country+" · "+d.capital)}/>`;
  };
  map.innerHTML=land.map(f=>path(f)).filter(Boolean).map(p=>`<path d="${p}" fill="#f3efe6" stroke="#cbcabc" stroke-width=".7"/>`).join("")+
    shapes.map(f=>{
      const d=rows.find(v=>v.iso3===f.id),p=d&&path(f);
      return p?`<path d="${p}" fill="${shade(d)}" stroke="white" stroke-width=".9" ${tipAttr(info(d),false)}/>`:"";
    }).join("")+`<path d="${path({type:"LineString",coordinates:circle.coordinates[0]})||""}" stroke="#08645d" stroke-width="2" visibility="${layers.has("radius")?"hidden":"visible"}" stroke-dasharray="3 4" fill="none" pointer-events="none"/>`+
    rows.map(marker).reverse().join("")+pin(home,false)+(target?pin(target,true):"");
  $("key").innerHTML=`<span><i>★</i> Home · ${home.country}</span>${target?'<span><i style="color:#494ea0">◆</i> Target · '+target.country+'</span>':""}<span><i style="color:#602c1c">•</i> Capitals</span>`;
  const keys=target?["home","target","capitals"]:["home","capitals"];
  [...$("key").children].forEach((el,i)=>setupLayer(el,keys[i]));
  setupLayer($("reach").firstElementChild,"radius");
  $("scale").innerHTML=key;
}
let zoomFrame;
function zoom(f,cx=map.clientWidth/2,cy=map.clientHeight/2){
  const [x,y]=projection.translate(),scale=projection.scale();
  const next=Math.max(25,Math.min(50000,scale*f));
  if(next===scale)return;
  const ratio=next/scale;
  projection.scale(next).translate([cx+(x-cx)*ratio,cy+(y-cy)*ratio]);
  if(!zoomFrame)zoomFrame=requestAnimationFrame(()=>{zoomFrame=null;draw()});
}
// A plain wheel scrolls the page. Ctrl or Cmd with the wheel, or a trackpad pinch, zooms.
let hintTimer;
map.addEventListener("wheel",e=>{
  if(!e.deltaY||!projection)return;
  if(!e.ctrlKey&&!e.metaKey){
    $("wheelHint").classList.add("on");
    clearTimeout(hintTimer);hintTimer=setTimeout(()=>$("wheelHint").classList.remove("on"),1100);
    return;
  }
  e.preventDefault();
  $("wheelHint").classList.remove("on");
  const bounds=map.getBoundingClientRect();
  const unit=e.deltaMode===1?32:e.deltaMode===2?bounds.height:Math.abs(e.deltaY)<40?6:1;
  const pixels=Math.max(-300,Math.min(300,e.deltaY*unit));
  tip.hidden=true;
  zoom(2**(-pixels/400),e.clientX-bounds.left,e.clientY-bounds.top);
},{passive:false});
$("plus").onclick=()=>zoom(1.5);
$("minus").onclick=()=>zoom(1/1.5);
$("fit").onclick=()=>fit();
$("world").onclick=()=>fit(true);
let drag;
map.onpointerdown=e=>{drag=[e.clientX,e.clientY,...projection.translate()]};
map.onpointerup=map.onpointercancel=()=>{drag=null};
map.onpointermove=e=>{
  if(!drag||!e.buttons)return;
  const [x,y,a,b]=drag;
  if(Math.hypot(e.clientX-x,e.clientY-y)<5)return;
  map.setPointerCapture(e.pointerId);
  projection.translate([a+e.clientX-x,b+e.clientY-y]);draw();
};
const colors=["#00675c","#ad411d","#976500","#475da5"];
const label=(x,y,text,anchor="middle")=>`<text x="${x}" y="${y}" text-anchor="${anchor}">${text}</text>`;
const line=(x,y,u,v,dash="")=>`<line x1="${x}" y1="${y}" x2="${u}" y2="${v}" stroke="${dash?"#08786c":"#dce4e4"}" stroke-dasharray="${dash||"none"}"/>`;
const ticks=[0,20,40,60,80,100];
function profiles(){
  const group=[target||home,...rows.slice(0,3)];
  const w=$("profile").clientWidth,small=w<525,l=small?15:178;
  const x=v=>l+(w-l-15)*v/100,y=i=>(small?38:20)+i*(small?61:50);
  let svg=ticks.map(n=>line(x(n),y(0),x(n),y(5))+label(x(n),y(5)+25,n)).join("");
  svg+=label((l+w-15)/2,y(5)+48,"Hofstede score");
  svg+=labels.map((_,i)=>line(l,y(i),w-15,y(i))).join("");
  const names=labels.map((s,i)=>label(small?0:l-10,y(i)+(small?-18:4),s,small?"start":"end")).join("");
  group.forEach((d,j)=>{
    if(hiddenProfiles.has(j)) return;
    let path="",move=true,dots="";
    dims.forEach((k,i)=>{
      if(d[k]==null){move=true;return}
      path+=(move?"M":"L")+x(d[k])+" "+y(i);move=false;
      dots+=`<circle cx="${x(d[k])}" cy="${y(i)}" r="5" stroke="white" fill="${colors[j]}" ${tipAttr(d.country+"\n"+labels[i]+" · "+d[k])}/>`;
    });
    svg+=`<path d="${path}" fill="none" stroke="${colors[j]}" stroke-width="${j?2:3.5}" stroke-dasharray="${["none","7 3","2 2","9 3 2 3"][j]}" pointer-events="none"/>`+dots;
  });
  svg+=names;
  $("profile").innerHTML=`<svg height="${y(5)+56}">${svg}</svg>`;
  $("series").innerHTML=group.map((d,i)=>`<button style="--color:${colors[i]}" aria-pressed="${!hiddenProfiles.has(i)}">${d.country}</button>`).join("");
  $("series").querySelectorAll("button").forEach((el,i)=>el.onclick=()=>{
    if(hiddenProfiles.has(i))hiddenProfiles.delete(i);else hiddenProfiles.add(i);
    profiles();$("series").children[i].focus();
  });
  $("scores").innerHTML="<table><thead><tr><th>Dimension</th>"+group.map(d=>"<th>"+d.country+"</th>").join("")+"</tr></thead><tbody>"+dims.map((k,i)=>"<tr><td>"+labels[i]+"</td>"+group.map(d=>"<td>"+(d[k]??"—")+"</td>").join("")+"</tr>").join("")+"</tbody></table>";
}
function trade(){
  const group=topTen.filter(d=>d.price!=null);
  const {shade,key}=ramp(group);
  $("bubbleScale").innerHTML=key;
  $("tradeNote").textContent=group.length?"Larger dots are closer to home. The dashed line marks home prices. Only destinations with price data appear.":"Price-level data are unavailable for these destinations.";
  if(!group.length){$("bubbles").innerHTML="";return}
  const w=$("bubbles").clientWidth,l=35,r=w-20;
  const prices=[100,...group.map(d=>d.price)],min=Math.min(...prices),max=Math.max(...prices);
  const step=Math.max(1,Math.ceil((max-min)/(w<420?3:6)));
  const low=Math.max(0,Math.floor(min/step-0.4)*step),high=Math.ceil(max/step+0.4)*step;
  const x=v=>l+(v-low)/(high-low)*(r-l),y=v=>340-v*2.88;
  let svg=label(0,22,"Cultural "+metric.toLowerCase(),"start")+label((l+r)/2,390,"Price relative to home (%)");
  for(let n=low;n<=high;n+=step)svg+=label(x(n),361,n);
  svg+=ticks.map(n=>label(l-6,y(n)+4,n,"end")+line(l,y(n),r,y(n))).join("")+line(x(100),40,x(100),340,"4 4");
  const points=group.map(d=>({d,u:x(d.price),v:y(d.culture),size:Math.min(11,Math.max(4,12-d.distance/800))}));
  const boxes=points.map(({u,v,size:s})=>[u-s,v-s,u+s,v+s]);
  for(const {d,u,v,size} of points){
    const len=7*d.country.length+9;
    for(const dy of [-size-6,size+14,-38,42,-55,59,-72,76]){
      const mid=Math.max(l+len/2,Math.min(r-len/2,u)),a=mid-len/2,b=v+dy-12;
      if(b<28||b>323||boxes.some(([tx,ty,bx,by])=>a<bx&&a+len>tx&&b<by&&b+16>ty))continue;
      boxes.push([a,b,a+len,b+16]);
      if(Math.abs(dy)>26||Math.abs(mid-u)>15) svg+=`<path d="M${u} ${v}L${mid} ${v+dy+(dy<0?3:-12)}" stroke="#849696" fill="none"/>`;
      svg+=label(mid,v+dy,d.country);
      break;
    }
  }
  $("bubbles").innerHTML='<svg height="400">'+svg+points.map(({d,u,v,size})=>`<circle cx="${u}" cy="${v}" r="${size}" stroke="white" stroke-width="1.5" fill="${shade(d)}" ${tipAttr(info(d)+"\nPrice vs home "+fmt(d.price)+"%")}/>`).join("")+"</svg>";
}
function charts(){profiles();trade()}
map.ondblclick=()=>fit(world);
// Zoom a chart by selecting a rectangle. Keep the SVG and its hover targets together.
for(const id of ["profile","bubbles"]){
  const host=$(id);
  host.title="Drag to zoom. Double-click or press Escape to reset.";
  host.tabIndex=0;
  host.setAttribute("aria-label",host.title);
  let start,box;
  function cancel(){
    box?.remove();box=null;start=null;
  }
  function restore(){
    cancel();host.querySelector("svg")?.removeAttribute("viewBox");
  }
  host.ondblclick=restore;
  host.onkeydown=e=>{if(e.key==="Escape")restore()};
  host.onpointerdown=e=>{
    if(e.button!==0||e.pointerType==="touch")return;
    const svg=host.querySelector("svg");
    if(!svg)return;
    cancel();
    start=[e.clientX,e.clientY];
    box=document.createElementNS(svg.namespaceURI,"rect");
    svg.append(box);
    host.setPointerCapture(e.pointerId);
  };
  host.onpointermove=e=>{
    if(!start)return;
    const svg=box.ownerSVGElement;
    if(!svg?.getScreenCTM())return cancel();
    const inverse=svg.getScreenCTM().inverse();
    const a=new DOMPoint(...start).matrixTransform(inverse);
    const b=new DOMPoint(e.clientX,e.clientY).matrixTransform(inverse);
    box.setAttribute("x",Math.min(a.x,b.x));
    box.setAttribute("y",Math.min(a.y,b.y));
    box.setAttribute("width",Math.abs(a.x-b.x));
    box.setAttribute("height",Math.abs(a.y-b.y));
  };
  host.onpointercancel=cancel;
  host.onpointerup=e=>{
    if(!box)return;
    if(Math.abs(e.clientX-start[0])>12&&Math.abs(e.clientY-start[1])>12){
      const {x,y,width,height}=box.getBBox();
      if(width>1&&height>1)box.ownerSVGElement.setAttribute("viewBox",[x,y,width,height].join(" "));
    }
    cancel();
  };
}
const tip=$("tip");
function showTip(e){
  const node=e.target.closest("[data-tip]");
  if(!node||drag&&e.buttons){tip.hidden=true;return}
  const box=node.getBoundingClientRect();
  const x=e.clientX??box.x,y=e.clientY??box.y;
  tip.hidden=false;
  tip.textContent=node.dataset.tip;
  tip.style.left=Math.max(6,Math.min(innerWidth-tip.offsetWidth-8,x+13))+"px";
  tip.style.top=Math.max(5,y+tip.offsetHeight+20>innerHeight?y-tip.offsetHeight-12:y+13)+"px";
}
for(const type of ["pointermove","focusin","click"])document.addEventListener(type,showTip);
for(const type of ["pointerleave","scroll","focusout","keydown"])document.addEventListener(type,()=>tip.hidden=true);
$("controls").oninput=e=>{if(e.target.id==="home")targets();update()};
$("reset").onclick=reset;
$("help").onclick=$("sources").onclick=()=>document.querySelector("dialog").showModal();
$("close").onclick=()=>document.querySelector("dialog").close();
reset();
new ResizeObserver(()=>{fit(world);if(rows.length)charts()}).observe($("map"));
