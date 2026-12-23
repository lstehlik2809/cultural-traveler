"use strict";
const dims = ["pdi","idv","mas","uai","lto","ivr"];
const earth = 6371.0088;
function km(a,b) {
  const rad = Math.PI / 180;
  const lat = a.capital_lat * rad, lat2 = b.capital_lat * rad;
  const h = Math.sin((lat2-lat)/2)**2 + Math.cos(lat)*Math.cos(lat2)*
    Math.sin((b.capital_lon*rad-a.capital_lon*rad)/2)**2;
  return 2*earth*Math.asin(Math.sqrt(Math.min(1,h)));
}
function recommend(data,{home,target,mode,radius,share,weights}) {
  const ref = mode === "twin" ? target : home;
  const limit = mode === "twin" ? km(home,ref) : Infinity;
  const rows = [];
  for (const dest of data) {
    if (dest.iso3 === home.iso3 || dest.iso3 === ref.iso3) continue;
    const distance = km(home,dest);
    if (distance > radius || distance >= limit) continue;

    const shared = dims.filter(k => ref[k]!=null && dest[k]!=null && weights[k]>0);
    if (shared.length < 4) continue;
    const sum = shared.reduce((s,k)=>s+weights[k],0);
    const square = shared.reduce((s,k)=>s+weights[k]*((dest[k]-ref[k])/100)**2,0);
    const difference = Math.min(100,100*Math.sqrt(square/sum));
    const culture = mode === "contrast" ? difference : 100-difference;
    const a = home.price_level, b = dest.price_level;
    const price = a && b!=null ? 100*b/a : null;
    const affordability = a!=null && b!=null && Math.max(a,b)>0 ?
      Math.max(0,Math.min(100,50+50*(a-b)/Math.max(a,b))) : null;
    const score = affordability==null ? culture : share*culture+(1-share)*affordability;
    rows.push({...dest,coverage:shared.length,distance,difference,culture,price,affordability,score});
  }
  return rows.sort((a,b)=>b.score-a.score || a.distance-b.distance ||
    (a.country<b.country ? -1 : a.country>b.country ? 1 : 0));
}
