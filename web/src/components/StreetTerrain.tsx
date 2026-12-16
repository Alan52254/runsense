import {useEffect, useRef, useState} from "react";
import * as maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import type { RoutePoint } from "../lib/runTrack.ts";

import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
maplibregl.setWorkerUrl(workerUrl);

export default function StreetTerrain({points, colors, selected, tilted, en}: {
  points: RoutePoint[]; colors: string[]; selected: number; tilted: boolean; en: boolean;
}) {
  const element = useRef<HTMLDivElement>(null);
  const [map, setMap] = useState<maplibregl.Map>();
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    if (!element.current) return;
    let instance: maplibregl.Map;
    try {
      instance = new maplibregl.Map({
        container: element.current, zoom: 13, center: [points[0][0],points[0][1]],
        style: {
          version: 8,
          sources: {
            "dark-basemap": {
              type: "raster",
              attribution: '<a href="https://www.openstreetmap.org/copyright">© OpenStreetMap</a>',
              tiles: [
                import.meta.env.VITE_MAP_TILE_URL ||
                  "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
              ],
              tileSize: 256,
              maxzoom: 19,
            },
            "terrain-dem": {
              type: "raster-dem",
              tiles: ["https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"],
              attribution: "Elevation tiles · AWS Open Data",
              encoding: "terrarium",
              tileSize: 256,
              maxzoom: 15,
            },
          },
          layers: [
            {
              id: "dark-basemap-layer",
              type: "raster",
              source: "dark-basemap",
              paint: import.meta.env.VITE_MAP_TILE_URL
                ? {
                    "raster-brightness-max": 0.92,
                    "raster-contrast": 0.12,
                  }
                : {
                    "raster-saturation": -0.8,
                    "raster-brightness-max": 0.62,
                    "raster-contrast": 0.25,
                  },
            },
          ],
          terrain: {
            source: "terrain-dem",
            exaggeration: 1.35,
          },
        },

      });
    } catch { setFailed(true); return; }
    instance.on("error", () => setFailed(true));
    instance.once("style.load", () => {
      instance.addSource("route", {type:"geojson",data:{type:"FeatureCollection",features:[]}});
      instance.addLayer({id:"trace",type:"line",source:"route",layout:{"line-cap":"round"},paint:{"line-width":5,"line-color":["get","color"]}});
      instance.addControl(new maplibregl.NavigationControl(), "top-right");
      setMap(instance);
    });
    return () => { instance.remove(); };
    // The route is updated below without recreating the map.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  useEffect(() => {
    if (!map) return;
    const bounds = new maplibregl.LngLatBounds();
    points.forEach(([x,y])=>bounds.extend([x,y]));
    map.resize();
    map.fitBounds(bounds,{padding:54,bearing:tilted?-18:0,maxZoom:17,duration:0});
    map.setPitch(tilted?52:0);
    const css = getComputedStyle(element.current!);
    map.getSource<maplibregl.GeoJSONSource>("route")?.setData({
      type:"FeatureCollection",
      features:points.slice(1).map(([x,y],i)=>({
        type:"Feature", geometry:{type:"LineString",coordinates:[[points[i][0],points[i][1]],[x,y]]},
        properties:{color:css.getPropertyValue(colors[i+1]).trim()}
      }))
    });
  },[points,colors,map,tilted]);
  useEffect(()=>{
    if(!map) return;
    const [x,y] = points[selected];
    const marker = new maplibregl.Marker({color:getComputedStyle(element.current!).getPropertyValue("--accent").trim()}).setLngLat([x,y]).addTo(map);
    return ()=>{marker.remove()};
  },[map,points,selected]);
  return <><div className="run-map-3d-canvas" ref={element}/>{failed && <p role="status">{en?"Some map tiles are unavailable. Switch to trace view.":"部分地圖無法載入，請切回軌跡。"}</p>}</>;
}
