import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

// Offline diagnostic only. Never changes market or projection readiness.
export const books = ["fanduel", "draftkings", "betmgm", "pinnacle"];
export const markets = ["receiving_yards", "receptions", "rush_rec_yards", "rushing_yards",
  "passing_yards", "moneyline", "spread", "total", "q2_moneyline", "q2_spread", "h1_moneyline"];
const overUnder = new Set(markets.filter(m => !m.endsWith("spread") && !m.endsWith("moneyline")));
const utc = value => typeof value === "string" &&
  /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)$/.test(value) &&
  Number.isFinite(Date.parse(value)) ? Date.parse(value) : null;
const norm = v => typeof v === "string" ? v.trim().toLowerCase() : "";
const price = v => Number.isSafeInteger(v) && Math.abs(v) >= 100;
const half = v => Number.isSafeInteger(v * 2) && typeof v === "number";
const digest = v => typeof v === "string" && /^[\da-f]{64}$/.test(v);
function declaration(row) {
  const m = row.market;
  return /^alt_/.test(m) || /^alternate\b/i.test(row.mname || "") ? "alternate" :
    row.is_main === true || norm(row.mname) === m.replaceAll("_", " ") ? "main" : "unspecified";
}
export function audit(artifact, event = {}, {asOfUtc, maxAgeMinutes = 90} = {}) {
  const kickoff = event.game_id === artifact.game_id ? utc(event.kickoff_utc) : null;
  const asOf = utc(asOfUtc), capture = utc(artifact.retrieved_utc);
  if (asOf === null || !Number.isFinite(maxAgeMinutes) || maxAgeMinutes <= 0)
    throw Error("Require timezone-explicit as-of and positive max age");
  const range = maxAgeMinutes * 60_000;
  const usableCapture = capture !== null && kickoff !== null && capture <= asOf &&
    asOf < kickoff && asOf - capture <= range;
  const byBook = {};
  for (const book of books) {
    byBook[book] = {};
    for (const market of markets) {
      const rows = artifact.rows.filter(r => r.book === book &&
        (r.market === market || r.market === "alt_" + market) && r.reference_only !== true && price(r.american));
      const rejected = {}, report = {labeled_rows: rows.length, strict_rows: 0, paired_rungs: 0,
        strict_paired_rungs: 0, explicit_main_with_paired_alts_both_10_to_15: 0,
        explicit_main_with_strict_paired_alts_both_10_to_15: 0, rejected};
      byBook[book][market] = report;
      function eligible(r) {
        const q = utc(r.quote_utc);
        const provenance = r.source_book === book && digest(r.source_sha256) &&
          typeof r.source_event_id === "string" && r.source_event_id.length > 0 &&
          r.source_event_id === event.book_event_ids?.[book];
        return usableCapture && provenance && q !== null && q <= capture && asOf - q <= range;
      }
      const groups = new Map();
      for (const r of rows) {
        const strict = eligible(r);
        if (strict) report.strict_rows++;
        else {
          const reason = !usableCapture ? "unverified_or_stale_capture_kickoff" :
            utc(r.quote_utc) === null ? "missing_quote_clock" : "quote_clock_or_provenance";
          rejected[reason] = (rejected[reason] || 0) + 1;
        }
        const isProp = overUnder.has(market) && !market.endsWith("total");
        const subject = isProp ? norm(r.player) : "game";
        const side = norm(r.side);
        const isML = market.endsWith("moneyline"), isSpread = market.endsWith("spread");
        const declared = declaration(r);
        const teams = Object.entries(event.teams || {}).flatMap(([k,v])=>[norm(k),norm(v)]);
        if (!subject || (!isML && !half(r.line)) ||
            (isML && r.line != null && r.line !== 0) ||
            (overUnder.has(market) ? !["over","under"].includes(side) : !teams.includes(side))) continue;
        const canonicalSide = Object.entries(event.teams || {}).find(([k,v])=>[norm(k), norm(v)].includes(side))?.[0];
        const key = JSON.stringify([subject, isML ? null : isSpread ? (canonicalSide === event.home ? r.line : -r.line) : r.line]);
        if (!groups.has(key)) groups.set(key, {});
        const sides = groups.get(key), selection = overUnder.has(market) ? side : canonicalSide;
        (sides[selection] ??= []).push({strict, declared, price:r.american, event:r.source_event_id, digest:r.source_sha256});
      }
      const paired = [], strictPaired = [];
      function classify(sides, strict) {
        const pairs = Object.values(sides).map(list=>list.filter(r=>!strict || r.strict));
        if (pairs.length !== 2 || pairs.some(p=>!p.length || new Set(p.map(x=>x.price)).size !== 1)) return null;
        if (strict && new Set(pairs.flat().map(x=>JSON.stringify([x.event,x.digest]))).size !== 1) return null;
        const declarations = new Set(pairs.flat().map(r=>r.declared));
        return declarations.size === 1 ? [...declarations][0] : "unspecified";
      }
      for (const [key, sides] of groups) {
        const [subject, line] = JSON.parse(key);
        const k = classify(sides, false), s = classify(sides, true);
        if (k) paired.push({subject,line,k});
        if (s) strictPaired.push({subject,line,k:s});
      }
      function ladders(rungs, minimum, maximum) {
        return rungs.filter(a => a.k === "main" && a.line !== null &&
          rungs.filter(b=>a.subject===b.subject && b.k==="main").length===1 &&
          [-1,1].every(sign=>rungs.some(b=>{
            const d = sign*(b.line-a.line);
            return b.subject===a.subject && b.k==="alternate" && d>=minimum && d<=maximum;
          }))).length;
      }
      report.paired_rungs = paired.length;
      report.strict_paired_rungs = strictPaired.length;
      report.explicit_alternate_paired_rungs = paired.filter(x => x.k === 'alternate').length;
      report.explicit_alternate_strict_paired_rungs = strictPaired.filter(x => x.k === 'alternate').length;
      const band = market.endsWith("_yards") ? [10, 15] :
        market === "receptions" ? [1, 2] : market.endsWith("spread") || market === "total" ? [0.5, 3] : null;
      report.alternate_distance_band = band;
      report.main_with_paired_alts_in_band = band ? ladders(paired, ...band) : null;
      report.main_with_strict_paired_alts_in_band = band ? ladders(strictPaired, ...band) : null;
      report.explicit_main_with_paired_alts_both_10_to_15 = ladders(paired, 10, 15);
      report.explicit_main_with_strict_paired_alts_both_10_to_15 = ladders(strictPaired, 10, 15);
    }
  }
  return {schema: 'nfl-market-coverage-audit/1', source_bytes_independently_verified: false, game_id: artifact.game_id, retrieved_utc: artifact.retrieved_utc, matched_event_kickoff: kickoff !== null,
    artifact_source: artifact.source ?? null, as_of_utc: asOfUtc, books: byBook};
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [asOfUtc, eventsPath, ...paths] = process.argv.slice(2);
  if (!asOfUtc || !eventsPath || !paths.length) {
    console.error("Usage: node tools/market_coverage_audit.mjs AS_OF_UTC EVENTS_JSON_OR_DASH ARTIFACT.json [...]");
    process.exit(2);
  }
  // Event map must come from independent evidence. Clock/provenance fields are
  // only structural checks; this tool does not authenticate the referenced raw bytes.
  const events = eventsPath === "-" ? {} : JSON.parse(readFileSync(eventsPath, "utf8"));
  const result = paths.map(path => {
    const artifact = JSON.parse(readFileSync(path, "utf8"));
    return {artifact_path: path, ...audit(artifact, events[artifact.game_id], {asOfUtc})};
  });
  console.log(JSON.stringify(result, null, 2));
}
