import { useState } from "react";
import { parseGpx, tracks } from "../lib/runTrack.ts";
import { useAuth } from "../state/AuthContext.tsx";
import { RunMap3D, type RoutePoint } from "./RunMap3D.tsx";

type SegmentLike = { kind: string };
type RouteShape = "track" | "loop" | "outback";

function hashSeed(input: string): number {
  let h = 2166136261;
  for (let i = 0; i < input.length; i += 1) {
    h ^= input.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return h >>> 0;
}

function inferShape(structure: readonly SegmentLike[] | undefined, distanceKm: number | null): RouteShape {
  if (structure?.some((s) => s.kind === "interval")) return "track";
  if ((distanceKm ?? 0) >= 14) return "loop";
  if (structure?.some((s) => s.kind === "work")) return "outback";
  return "loop";
}

function buildRoutePath(shape: RouteShape, seed: number): {
  d: string;
  start: [number, number];
  end: [number, number];
} {
  const jx = ((seed % 11) - 5) * 1.8;
  const jy = (((seed >> 4) % 11) - 5) * 1.4;

  if (shape === "track") {
    return {
      d: "M 70 46 L 190 46 A 34 34 0 0 1 190 114 L 70 114 A 34 34 0 0 1 70 46 Z",
      start: [70, 114],
      end: [190, 114],
    };
  }

  if (shape === "outback") {
    const p1x = 46 + jx;
    const p1y = 118 + jy * 0.4;
    const p2x = 112 - jx * 0.6;
    const p2y = 78 + jy;
    const p3x = 178 + jx * 0.7;
    const p3y = 54 - jy * 0.6;
    const p4x = 224 + jx * 0.4;
    const p4y = 34 + jy * 0.5;
    return {
      d: `M ${p1x} ${p1y} Q ${(p1x + p2x) / 2 - 12} ${p1y - 24} ${p2x} ${p2y} T ${p3x} ${p3y} Q ${p3x + 28} ${p3y - 12} ${p4x} ${p4y}`,
      start: [p1x, p1y],
      end: [p4x, p4y],
    };
  }

  // Organic riverfront / park loop
  const sx = 64 + jx * 0.6;
  const sy = 116 + jy * 0.4;
  return {
    d: `M ${sx} ${sy} C ${sx - 28} ${sy - 36}, ${sx + 18} ${38 + jy}, ${126 + jx} ${34 + jy * 0.5} C ${190 + jx} ${30 - jy}, ${228} ${72 + jy}, ${204 - jx * 0.5} ${108} C ${176} ${132}, ${114} ${128 + jy * 0.4}, ${sx + 10} ${sy + 2}`,
    start: [sx, sy],
    end: [sx + 10, sy + 2],
  };
}

/** Strava-inspired route trace card or Garmin-style hero background silhouette. */
export function RoutePreview({
  seedId,
  structure,
  distanceKm,
  elevationGainM,
  locale,
  variant = "card",
  routePoints,
}: {
  seedId: string;
  structure?: readonly SegmentLike[];
  distanceKm: number | null;
  elevationGainM?: number;
  locale: "zh-TW" | "en";
  variant?: "card" | "watermark";
  routePoints?: RoutePoint[] | null;
}) {

  const shape = inferShape(structure, distanceKm);

  if (variant === "watermark") {
    const { d } = buildRoutePath(shape, hashSeed(seedId));
    return (
      <svg
        className="ath-hero-route-wm"
        viewBox="0 0 260 150"
        fill="none"
        aria-hidden="true"
      >
        <path d={d} className="ath-hero-route-wm-path" />
      </svg>
    );
  }

  return <HistoryRoute key={seedId} id={seedId} shape={shape} distanceKm={distanceKm} locale={locale}
    routePoints={routePoints} elevationGainM={elevationGainM} />;
}

function HistoryRoute({id,shape,distanceKm,locale,routePoints}:{
  id:string;shape:RouteShape;distanceKm:number|null;locale:"en"|"zh-TW";routePoints?:RoutePoint[]|null;elevationGainM?:number;
}) {
  const {auth}=useAuth();
  const en=locale==="en";
  const [imported,setImported]=useState<RoutePoint[]>();
  const [revision,setRevision]=useState(0);
  const [error,setError]=useState(false);
  const [demo,setDemo]=useState(false);
  const recorded=tracks.get(auth?.athlete.id + "/" + id)??routePoints;
  const points=imported??recorded;
  return <div className="route-preview-card">
    {!points&&!demo&&<p className="field-hint">{en?"No saved GPS track. Open a GPX on this device.":"這筆活動沒有 GPS 軌跡。可開啟本機 GPX 檔回放，不會上傳檔案。"}</p>}
    <div className="track-tools">
      <label>{en?"Local GPX":"本機 GPX"} <input type="file" accept=".gpx" onChange={async e=>{
        const file=e.currentTarget.files?.[0];
        if(!file)return;
        e.currentTarget.value="";
        try{
          if(file.size>12*1024*1024)throw Error("size");
          setImported(parseGpx(await file.text()));setRevision(v=>v+1);setDemo(false);setError(false);
        }catch{setError(true)}
      }}/></label>
      {imported&&<button type="button" onClick={()=>setImported(undefined)}>{en?"Close GPX":"關閉 GPX"}</button>}
      {!points&&<button type="button" onClick={()=>setDemo(!demo)}>{demo?(en?"Close sample":"關閉示範"):(en?"Try 3D replay":"試用 3D 回放")}</button>}
    </div>
    {error&&<p role="alert">{en?"Choose a single-segment GPX under 12 MB.":"請選擇小於 12 MB 且含單段軌跡的 GPX。"}</p>}
    {imported&&<small>{en?"Local file, not verified against the activity":"本機檔案，未核對是否為同一次活動"}</small>}
    {(points||demo)&&<RunMap3D key={imported?"gpx"+revision:id} routePoints={points} shape={shape} demo={demo}
      distanceKm={distanceKm} locale={locale}/>}
  </div>;
}
