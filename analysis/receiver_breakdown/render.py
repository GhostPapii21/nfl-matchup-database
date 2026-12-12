"""Markdown view of the breakdown (one section per team)."""
from __future__ import annotations


def _f(x, pct=False, n=1):
    if x is None:
        return "unknown"
    if pct:
        return f"{100 * x:.0f}%"
    return f"{x:.{n}f}" if isinstance(x, float) else str(x)


def _rk(v, r):
    return f"{_f(v, pct=True)} (#{r})" if v is not None and r else _f(v, pct=True)


def to_markdown(rows, meta) -> str:
    L = [f"# Receiver / TE breakdown: {meta['game_id']}", "",
         f"**{meta['label']}.** projection_ready = false. Cutoff {meta['cutoff']} (only games before it; prior weeks through "
         f"{meta['prior_weeks_max']}). Generated {meta['generated_et']}.", "",
         f"> {meta['caveat']}", "",
         f"- FanDuel lines: {meta['fd_lines_source']}",
         f"- Coverage shell (team tendency): {meta['shell_source'] or 'unknown (no snapshot dated before cutoff)'}",
         f"- Game-level man coverage faced: {meta['sharp_game_level_source']}",
         f"- Tier definition: {meta['tier_definition']}",
         f"- Defense rank basis: {meta['def_rank_basis']}",
         f"- Pressure: {meta['pressure_label']}",
         f"- Game context: spread {meta['game_context'].get('spread_line_home')} (home favored by; {meta['game_context'].get('spread_source')}), "
         f"weather flags {meta['game_context'].get('weather_flags')}, stale {meta['game_context'].get('stale') or 'none'}",
         f"- Distribution: {meta.get('sim_source') or 'no sim draws passed; p10/p90 and P(over) are a labelled range approximation'}", ""]
    for team in dict.fromkeys(r["team"] for r in rows):
        tr = [r for r in rows if r["team"] == team]
        r0 = tr[0]
        L += [f"## {team} receivers vs {r0['opponent']} defense", ""]
        L += [f"**QB:** {r0.get('qb_starter') or 'unknown'} ({r0.get('qb_basis', '')}). EPA/db clean {_f(r0.get('qb_epa_db_clean'), n=3)} vs pressured "
              f"{_f(r0.get('qb_epa_db_pressured'), n=3)} (drop rank {_f(r0.get('qb_pressure_drop_rank'))} of {_f(r0.get('qb_rank_pool'))}, 1 = most resilient); "
              f"pressured cmp {_f(r0.get('qb_cmp_pressured'), pct=True)}, YPA {_f(r0.get('qb_ypa_pressured'), n=2)} on {_f(r0.get('qb_n_att_pressured'))} att; "
              f"blitzed EPA/db {_f(r0.get('qb_epa_db_blitzed'), n=3)} vs not {_f(r0.get('qb_epa_db_not_blitzed'), n=3)}. Pressure = QB hit or sack (proxy)."
              + (f" Season dropback leader differs: {r0['qb_season_dropback_leader_if_different']}." if r0.get('qb_season_dropback_leader_if_different') else ""), ""]
        L += [f"**{r0['opponent']} defense:** pressure {_rk(r0['def_pressure_rate'], r0['def_pressure_rank'])} (PFR), blitz "
              f"{_rk(r0['def_blitz_rate'], r0['def_blitz_rank'])} (FTN), man {_f(r0['def_man_pct'])}% / zone {_f(r0['def_zone_pct'])}%, one-high "
              f"{_f(r0['def_one_high_pct'])}% / two-high {_f(r0['def_two_high_pct'])}% (Sharp snapshot). Ranks: 1 = highest.", ""]
        dl = r0.get("defenders_primary")
        if dl:
            L.append("**Primary coverage defenders** (" + r0["defenders_note"] + "): " + "; ".join(
                f"{d['player']} {d['pos'] or '?'} {d['targets']} tgt, {_f(d['yds_per_tgt'])} yds/tgt, last snaps {_f(d['last_game_def_snap_pct'], pct=True) if d['last_game_def_snap_pct'] is not None else 'n/a'}"
                + (f", {d['injury_status']}" if d.get("injury_status") else "") for d in dl))
            L.append("")
        ol = r0.get("opp_defenders_on_field_last_game")
        if ol and ol.get("players"):
            L += [f"**{r0['opponent']} defensive starters, last game {ol['game_id']}** (gamebook lineups): " + ", ".join(ol["players"]), ""]
        L += [f"**Scheme ({team}):** play-action {_f(r0['team_play_action_rate'], pct=True)}, shotgun {_f(r0['team_shotgun_rate'], pct=True)}, "
              f"pass rate {_f(r0['team_pass_rate'], pct=True)}.", ""]
        L += ["| Player | Pos | Tier (idx) | Def rank vs pos | Plain med | Tiered med | 60% range | 1.5x range | p10/p50/p90 | FD line (price) | Gap | P>line / +10 / +20 | Call (research) | aDOT | Deep% | Top zones vs D | Flags |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for r in tr:
            rng = f"{_f(r['range_lo'])}–{_f(r['range_hi'])}" if r["range_lo"] is not None else "unknown"
            rw = f"{_f(r['range_lo_widened'])}–{_f(r['range_hi_widened'])}" if r["range_lo_widened"] is not None else "unknown"
            L.append(f"| {r['player']} | {r['position']} | {r['tier']} ({_f(r['tier_volume_index'], n=2)}) | #{r['def_yds_allowed_rank']} {r['def_tier']} "
                     f"({_f(r['def_yds_allowed_pg_to_pos'])}/g) | {_f(r['proj_plain_median'])} | {_f(r['proj_tiered_median'])} | {rng} | {rw} | "
                     f"{_f(r['dist_p10'])}/{_f(r['dist_p50'])}/{_f(r['dist_p90'])} | {_f(r['fd_line'])} ({_f(r['fd_over_price'])}) | {_f(r['gap_vs_line'])} | "
                     f"{_f(r['p_over_line'], pct=True)} / {_f(r['p_over_line_plus10'], pct=True)} / {_f(r['p_over_line_plus20'], pct=True)} | "
                     f"{r['call_research_only'] or 'n/a'} | {_f(r['player_adot'])} | "
                     f"{_f(r['player_deep_target_share'], pct=True)} | {r['zone_note'] or 'unknown'} | {', '.join(r['data_flags']) or '-'} |")
        L.append("")
        L.append("Strengths / weaknesses vs defense types (2026 prior games, descriptive only, small n) and 2023-25 route / coverage history:")
        for r in tr:
            L.append(f"- **{r['player']}**: + {r['strengths_vs_def_types'] or 'none flagged'} | − {r['weaknesses_vs_def_types'] or 'none flagged'} "
                     f"(all 2026 games {_f(r['split_all_ypg'])} ypg, n={r['n_prior_games']}).")
            if r.get("hist_n_targets"):
                L.append(f"  2023-25 ({r['hist_seasons']}, {r['hist_n_targets']} tgts): routes {r['hist_route_tree_targeted'] or 'unknown'}; "
                         f"YPT vs man {_f(r['hist_ypt_vs_man'], n=2)} (n={r['hist_n_tgt_vs_man']}) / zone {_f(r['hist_ypt_vs_zone'], n=2)} (n={r['hist_n_tgt_vs_zone']}); "
                         f"one-high {_f(r['hist_ypt_vs_one_high'], n=2)} (n={r['hist_n_tgt_vs_one_high']}) / two-high {_f(r['hist_ypt_vs_two_high'], n=2)} "
                         f"(n={r['hist_n_tgt_vs_two_high']}); coverage fit vs {r['opponent']} {_f(r['coverage_fit_ypt'], n=2)} yds/tgt.")
            else:
                L.append("  2023-25 route / coverage history: none (no charted targets).")
        L.append("")
    L += ["## Columns that are null on purpose", ""] + [f"- `{k}`: {v}" for k, v in meta["null_reasons"].items()] + [""]
    return "\n".join(L)
