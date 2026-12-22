import test from "node:test";
import assert from "node:assert/strict";
import {audit} from "../market_coverage_audit.mjs";

const row = (line, side) => ({book:"fanduel", market:line===60?"receiving_yards":"alt_receiving_yards",
  player:"A", side, line, american:-110, is_main:line===60, source_book:"fanduel",
  source_sha256:"a".repeat(64), source_event_id:"e", quote_utc:"2026-12-20T10:40:00Z"});
const artifact = {game_id:"G", retrieved_utc:"2026-12-20T10:50:26Z",
  rows:[50,60,73].flatMap(l=>["Over","Under"].map(s=>row(l,s)))};
const event = {game_id:"G", kickoff_utc:"2026-12-20T18:00:00Z",book_event_ids:{fanduel:"e"}};
const options = {asOfUtc:"2026-12-20T10:56:09Z"};
const props = (a=artifact,e=event,o=options)=>audit(a,e,o).books.fanduel.receiving_yards;

test("exact paired opposite outcomes and explicitly identified ladder", () => {
  assert.equal(props().strict_paired_rungs,3);
  assert.equal(props().explicit_main_with_strict_paired_alts_both_10_to_15,1);
  assert.equal(props({...artifact, rows:artifact.rows.slice(1)}).explicit_main_with_strict_paired_alts_both_10_to_15,0);
});
test("missing kickoff, stale and future clocks fail closed", () => {
  assert.equal(props(artifact,{}).strict_rows,0);
  assert.equal(props(artifact,event,{...options,maxAgeMinutes:5}).strict_rows,0);
  assert.equal(props({...artifact,rows:artifact.rows.map(r=>({...r,quote_utc:"2026-12-20T11:00:00Z"}))}).strict_rows,0);
});
test("book mismatch and distinct sources do not become verified pairs", () => {
  assert.equal(props({...artifact,rows:artifact.rows.map(r=>({...r,source_book:"betmgm"}))}).strict_rows,0);
  assert.equal(props({...artifact,rows:artifact.rows.map(r=>({...r,source_sha256:(r.side==="Over"?"a":"b").repeat(64)}))}).strict_paired_rungs,0);
});

test("reception ladder uses actual quoted one- and two-catch increments", () => {
  const rows = [4, 5, 7].flatMap(line => ["Over", "Under"].map(side => ({
    ...row(60, side), market: line === 5 ? "receptions" : "alt_receptions",
    line, is_main: line === 5
  })));
  const result = audit({...artifact, rows}, event, options).books.fanduel.receptions;
  assert.equal(result.main_with_strict_paired_alts_in_band, 1);
  assert.equal(result.explicit_main_with_strict_paired_alts_both_10_to_15, 0);
});
