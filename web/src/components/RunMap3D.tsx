import {lazy, Suspense, useEffect, useMemo, useState} from "react";
import {splits, cumulative, maskEnds, pace, type RoutePoint} from "../lib/runTrack.ts";
export type {RoutePoint} from "../lib/runTrack.ts";
const Terrain = lazy(()=>import("./StreetTerrain.tsx"));
type ColorMode = "pace" | "hr" | "gradient";
type RouteShape = "track" | "loop" | "outback";

interface RunMap3DProps {
  routePoints?: RoutePoint[] | null;
  shape?: RouteShape;
  distanceKm?: number | null;
  elevationGainM?: number;
  locale: "zh-TW" | "en";
  isLive?: boolean;
  height?: number;
  demo?: boolean;
}

const TAIPEI_LOOP_DEMO: RoutePoint[] = [
  [121.5318, 25.0742, 6.2, 3.15, 142],
  [121.5346, 25.0751, 6.5, 3.28, 146],
  [121.5379, 25.0758, 7.1, 3.35, 149],
  [121.5416, 25.0761, 8.4, 3.42, 152],
  [121.5453, 25.0757, 9.8, 3.38, 154],
  [121.5488, 25.0745, 8.2, 3.51, 156],
  [121.5515, 25.0728, 6.9, 3.62, 158],
  [121.5498, 25.0713, 6.4, 3.45, 155],
  [121.5461, 25.0715, 6.1, 3.34, 151],
  [121.5422, 25.0721, 5.9, 3.29, 148],
  [121.5381, 25.0725, 6.0, 3.32, 147],
  [121.5342, 25.0731, 6.1, 3.41, 149],
  [121.5319, 25.0741, 6.2, 3.55, 153],
];

const TAIPEI_TRACK_DEMO: RoutePoint[] = [
  [121.5499, 25.0504, 12.0, 4.15, 156],
  [121.5508, 25.0504, 12.1, 4.35, 164],
  [121.5513, 25.0508, 12.1, 4.42, 169],
  [121.5512, 25.0513, 12.0, 4.25, 166],
  [121.5504, 25.0515, 12.0, 3.65, 152],
  [121.5496, 25.0513, 12.0, 3.85, 155],
  [121.5493, 25.0508, 12.0, 4.30, 165],
  [121.5498, 25.0504, 12.0, 4.48, 171],
];

const TAIPEI_OUTBACK_DEMO: RoutePoint[] = [
  [121.5228, 25.0764, 5.8, 3.25, 141],
  [121.5262, 25.0772, 6.4, 3.42, 147],
  [121.5299, 25.0778, 7.6, 3.58, 153],
  [121.5335, 25.0785, 9.2, 3.66, 157],
  [121.5374, 25.0789, 11.4, 3.74, 161],
  [121.5411, 25.0792, 13.8, 3.62, 163],
  [121.5375, 25.0787, 11.2, 3.79, 160],
  [121.5336, 25.0783, 9.0, 3.82, 158],
  [121.5298, 25.0776, 7.4, 3.75, 155],
  [121.5261, 25.0770, 6.3, 3.68, 152],
  [121.5230, 25.0763, 5.8, 3.71, 151],
];


function color(mode:ColorMode, point:RoutePoint, prev:RoutePoint, meters:number) {
  const neutral = "--text-muted";
  if(mode==="hr") return point[4] == null ? neutral : point[4]>155?"--accent":"--climate-cyan";
  if(mode==="gradient") return point[2]==null||prev[2]==null||meters<1 ? neutral :
    (point[2]-prev[2])/meters>0.015?"--accent":"--climate-cyan";
  return !point[3] ? neutral : point[3]>=3.33 ? "--accent" : point[3]>=2.78 ? "--text" : "--climate-cyan";
}

export function RunMap3D({routePoints,shape,distanceKm,locale,isLive=false,demo=false,height=310}:RunMap3DProps) {
  const en=locale==="en";
  const [mode,setMode]=useState<ColorMode>("pace");
  const [street,setStreet]=useState(false);
  const [tilted,setTilted]=useState(true);
  const [rotation,setRotation]=useState(-20);
  const [mask,setMask]=useState(true);
  const [cursor,setCursor]=useState<number|null>(null);
  const [playing,setPlaying]=useState(false);
  const raw=useMemo(()=>routePoints?.length ? routePoints : !demo ? [] :
    shape==="track"?TAIPEI_TRACK_DEMO:shape==="outback"?TAIPEI_OUTBACK_DEMO:TAIPEI_LOOP_DEMO,[routePoints,demo,shape]);
  const dist=useMemo(()=>cumulative(raw),[raw]);
  const rows=useMemo(()=>splits(raw,dist),[raw,dist]);
  const points=useMemo(()=>mask&&!demo&&!isLive ? maskEnds(raw,dist):raw,[raw,dist,mask,demo,isLive]);
  const meters=useMemo(()=>cumulative(points),[points]);
  const colors=useMemo(()=>points.map((p,i)=>color(mode,p,points[i-1]??p,meters[i]-meters[i-1])),[points,mode,meters]);
  const end=points.length-1;
  const selected=Math.max(0,Math.min(end,cursor??end));
  useEffect(()=>{
    if(!playing||selected>=end) return;
    const timer=setTimeout(()=>setCursor(Math.min(end,selected+Math.max(1,Math.ceil(end/180)))),Math.max(45,5000/end));
    return ()=>clearTimeout(timer);
  },[playing,selected,end]);
  const canMask=!demo&&!isLive&&raw.length>1;
  const privacy=canMask && <button type="button" aria-pressed={mask} onClick={()=>{setStreet(false);setMask(!mask);setCursor(null)}}>
    {mask?(en?"Show ends":"顯示頭尾"):(en?"Hide 200 m":"隱藏前後 200 m")}</button>;
  if(end<1) return <div className="track-tools">{raw.length>1?(en?"Too short after masking.":"隱藏頭尾後沒有足夠的軌跡。"):(en?"Waiting for GPS fixes":"等待 GPS 定位，請確認定位權限。")}{privacy}</div>;
  const current=points[selected];
  const angle=tilted?rotation*Math.PI/180:0;
  const elevation=points.find(p=>p[2]!=null)?.[2];
  const xy=points.map(([lon,lat,alt])=>{
    const x=(lon-points[0][0])*111320*Math.cos(lat*Math.PI/180), y=(points[0][1]-lat)*111320;
    return [x*Math.cos(angle)-y*Math.sin(angle),(x*Math.sin(angle)+y*Math.cos(angle))*(tilted?0.63:1)-
      (tilted&&alt!=null&&elevation!=null?(alt-elevation)*2:0)];
  });
  const xs=xy.map(p=>p[0]),ys=xy.map(p=>p[1]);
  const x0=Math.min(...xs),x1=Math.max(...xs),y0=Math.min(...ys),y1=Math.max(...ys);
  const scale=Math.min(550/Math.max(1,x1-x0),236/Math.max(1,y1-y0));
  const screen=xy.map(([x,y])=>[320+(x-(x0+x1)/2)*scale,150+(y-(y0+y1)/2)*scale]);
  const stride=Math.max(1,Math.ceil(end/1600));
  const sections=screen.flatMap((point,i)=>i>0&&(i%stride===0||i===end)?[{point,i,from:screen[Math.floor((i-1)/stride)*stride]}]:[]);
  const total=dist.at(-1)??0;
  const active=playing&&selected<end;
  return <section className="track-view" aria-label={en?"Route replay":"路線回放"}>
    <div className="track-summary">
      <strong>{(total/1000).toFixed(2)} km</strong>
      {demo?(en?"Sample track · not this activity":"示範軌跡，非本次實測"):(en?"GPS track":"GPS 軌跡")}
      {!demo&&distanceKm!=null && <span>{en?"Activity":"活動"} {distanceKm.toFixed(2)} km</span>}
    </div>
    <div className="track-tools">
      {(["pace","hr","gradient"] as const).map(key=><button key={key} type="button" aria-pressed={mode===key} onClick={()=>setMode(key)}>
        {key==="pace"?(en?"Pace":"配速"):key==="hr"?(en?"HR":"心率"):(en?"Grade":"坡度")}</button>)}
      <button type="button" aria-pressed={tilted} onClick={()=>setTilted(!tilted)}>{tilted?"3D":"2D"}</button>
      {privacy}
    </div>
    <div className="track-tools" role="group" aria-label={en?"Map style":"地圖模式"}>
      <button type="button" aria-pressed={!street} onClick={()=>setStreet(false)}>{en?"Trace":"軌跡"}</button>
      <button type="button" aria-pressed={street} onClick={()=>setStreet(true)}>{en?"Streets & terrain":"街道與地形"}</button>
      <small>{street?"OpenStreetMap · AWS":(en?"Online tiles request this area":"開啟地圖會向外部服務請求此區圖磚")}</small>
    </div>
    {street?<Suspense fallback={<p>{en?"Loading…":"載入中…"}</p>}><Terrain points={points} colors={colors} selected={selected} tilted={tilted} en={en}/></Suspense>:
      <svg viewBox="0 0 640 300" style={{"--track-height": height+"px"} as React.CSSProperties} role="img" aria-label={en?"Projected GPS trace":"GPS 軌跡投影"}>
        {tilted && sections.map(({point:[x,y],from:[a,b],i})=><path key={i} d={["M",a,b,"L",x,y,x,y+14,a,b+14,"Z"].join(" ")} fill={"var("+colors[i]+")"} opacity=".2"/>)}
        {sections.map(({point:[x,y],from:[a,b],i})=><line key={i} x1={a} y1={b} x2={x} y2={y} stroke={"var("+colors[i]+")"} strokeWidth="6" strokeLinecap="round" opacity={selected>=i?1:.44}/>)}
        <circle cx={screen[0][0]} cy={screen[0][1]} r="7" fill="var(--surface)" stroke="var(--text)" strokeWidth="3"/>
        <circle cx={screen[selected][0]} cy={screen[selected][1]} r="10" fill="var(--accent)" stroke="var(--text)" strokeWidth="4"/>
      </svg>}
    <small>{mode==="pace"?(en?"Orange ≤ 5:00 · Cyan > 6:00 /km":"橘 ≤ 5:00 · 青 > 6:00 /km"):mode==="hr"?"Orange > 155 bpm":"Orange > 1.5%"} · {en?"Grey = missing":"灰色為缺值"}</small>
    <div className="track-summary">
      <strong>{(meters[selected]/1000).toFixed(2)} km</strong>
      {pace(current[3])} · {current[2]?.toFixed(0)??"—"} m · {current[4]??"—"} bpm
    </div>
    <div className="track-tools">
      <button type="button" onClick={()=>{if(selected===end)setCursor(0);setPlaying(!active)}}>{active?(en?"Pause":"暫停"):(en?"Replay":"回放")}</button>
      <input type="range" aria-label={en?"Route position":"路線位置"} min={0} max={end} value={selected} onChange={e=>{setCursor(Number(e.target.value));setPlaying(false)}}/>
      {tilted&&!street&&<button type="button" onClick={()=>setRotation(rotation+45)}>{en?"Rotate":"旋轉"}</button>}
    </div>
    {!isLive && rows.length>0 && <details><summary>{en?"Kilometre splits":"每公里配速"} · {en?"GPS estimate":"全程 GPS 估算"}</summary>
      {rows.map(row=><div className="track-summary" key={row.km}><span>{row.km.toFixed(2)} km</span><strong>{row.label}</strong></div>)}
    </details>}
  </section>;
}
