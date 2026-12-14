/** Compact GPS point: [lon, lat, elevationM?, speedMps?, hrBpm?] */
export type RoutePoint = [
  number,
  number,
  number | null | undefined,
  number | null | undefined,
  number | null | undefined,
];

export function haversineMeters(lon1: number, lat1: number, lon2: number, lat2: number): number {
  const R = 6371000;
  const toRad = (d: number) => (d * Math.PI) / 180;
  const dLat = toRad(lat2 - lat1);
  const dLon = toRad(lon2 - lon1);
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}


export const tracks = new Map<string, RoutePoint[]>();

export function cumulative(points: RoutePoint[]) {
  let distance = 0;
  return points.map(([x,y], i) => {
    if (i) distance += haversineMeters(points[i-1][0],points[i-1][1],x,y);
    return distance;
  });
}

export function maskEnds(points: RoutePoint[], distances: number[]) {
  const end = distances.at(-1) ?? 0;
  return points.filter((_, i) => distances[i] >= 200 && end - distances[i] >= 200);
}

export function pace(speed: number | null | undefined) {
  if (!speed || speed <= 0 || !Number.isFinite(speed)) return "—";
  const seconds = Math.round(1000 / speed);
  return Math.floor(seconds/60) + ":" + String(seconds%60).padStart(2,"0") + " /km";
}

export function parseGpx(xml: string): RoutePoint[] {
  if (/<!DOCTYPE/i.test(xml)) throw Error("GPX");
  const doc = new DOMParser().parseFromString(xml,"application/xml");
  if (doc.querySelector("parsererror") || doc.doctype) throw Error("GPX");
  if (doc.getElementsByTagNameNS("*","trkseg").length > 1) throw Error("segments");
  const nodes = Array.from(doc.getElementsByTagNameNS("*","trkpt"));
  if (nodes.length < 2 || nodes.length > 100000) throw Error("GPX");
  let last: {x:number;y:number;t:number} | undefined;
  return nodes.map(node => {
    const x = Number(node.getAttribute("lon") ?? NaN);
    const y = Number(node.getAttribute("lat") ?? NaN);
    if (!(Math.abs(x)<=180 && Math.abs(y)<=85)) throw Error("GPS");
    const value = (key:string) => node.getElementsByTagNameNS("*",key)[0]?.textContent?.trim();
    const t = Date.parse(value("time") ?? "");
    const speed = last && t > last.t ? haversineMeters(last.x,last.y,x,y)*1000/(t-last.t) : null;
    last = {x,y,t};
    const metric = (key:string) => value(key) && Number.isFinite(Number(value(key))) ? Number(value(key)) : null;
    return [x,y,metric("ele"),metric("speed") ?? speed,metric("hr")];
  });
}


/** Split each recorded segment proportionally at the kilometre boundary. */
export function splits(points: RoutePoint[], distances: number[]) {
  const rows: {km:number; label:string}[] = [];
  let seconds = 0, meters = 0, missing = false;
  for (let i=1; i<points.length; i++) {
    const speed = points[i][3];
    let left = distances[i] - distances[i-1];
    while (left > 0) {
      const step = Math.min(left, 1000 - meters);
      if (speed && speed > 0) seconds += step / speed;
      else missing = true;
      meters += step;
      left -= step;
      if (meters >= 1000) {
        rows.push({km: rows.length+1, label: missing ? "—" : pace(1000/seconds)});
        meters = seconds = 0;
        missing = false;
      }
    }
  }
  if (meters >= 1) rows.push({km: rows.length + meters/1000, label: missing ? "—" : pace(meters/seconds)});
  return rows;
}
