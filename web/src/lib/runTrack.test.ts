import {test} from "node:test";
import assert from "node:assert/strict";
import {pace,cumulative,maskEnds,splits,type RoutePoint} from "./runTrack.ts";

test("mask by actual distance and keep missing metrics unknown",()=>{
  const points: RoutePoint[] = [0,1,2,3,4,5].map(i=>[121,25+i*.001,null,null,null]);
  assert.deepEqual(maskEnds(points,cumulative(points)),points.slice(2,4));
  assert.equal(pace(null),"—");
  assert.equal(splits(points,cumulative(points))[0].label,"—");
});
test("a GPS leg crossing a kilometre contributes time to both splits",()=>{
  const points: RoutePoint[] = [null,2,4].map(v=>[121,25,null,v,null]);
  assert.deepEqual(splits(points,[0,600,1500]),[{km:1,label:"6:40 /km"},{km:1.5,label:"4:10 /km"}]);
});
