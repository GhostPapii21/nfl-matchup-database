# Sunday Week 13 (2026-12-06): QB-blocked games and dashboards (research only, projection_ready=false)

## QB conditional branches (independent, NOT weighted)

Same QBs and evidence as draft PR #191. #191's own locked inputs cannot run on current main (its roster-hash guard
refuses the 2026-12-02T12:08Z roster the boards carry; see `research/sprint_2026-12-02/PR_RECONCILIATION.md`), so the
branches run on main's boards through the opt-in `--personnel` scenario (starter override + exclusion of the QB who
does not play). GSIS ids verified against the 2026 wk12 nflverse roster.

| branch | QBs | sim_v7 mc pass yds median |
|---|---|---|
| buf_ne_confirmed | Allen 00-0034857 vs DeVito 00-0038476 (Vrabel: DeVito starts) | Allen 211, DeVito 201 |
| sf_nyg_purdy_conditional | Purdy 00-0037834 vs McCarthy 00-0039923 (if Purdy is cleared) | Purdy 214, McCarthy 251 |
| sf_nyg_mac_conditional | Mac Jones 00-0036972 vs McCarthy (if Purdy cannot play) | Jones 214, McCarthy 251 |
| phi_ari_beck_conditional | Milton 00-0039398 vs Beck 00-0041561 (if Beck is healthy) | Milton 238, Beck 203 |
| phi_ari_slovis_conditional | Milton vs Slovis 00-0039577 (LaFleur: Slovis if Beck can't) | Milton 237, Slovis 203 |

Each branch: sim_v7 mc/gr (bias = mc recalibration), spatial and DOOE at 100,000 trials, cutoff 2026-12-06.
Outputs: `runs/sunday_qb_w13_20261202/<branch>/`; feeds: `dashboard/engine_feed/2026_13_BUF_NE.json` (confirmed) and
`dashboard/engine_feed/conditional/<branch>/` (SF-NYG and PHI-ARI stay without a main feed until a starter is confirmed).

**Finding:** the swap barely moves the numbers (Purdy 214 vs Mac Jones 214; Beck 203 vs Slovis 203). With 37 and 12
pre-cutoff dropbacks, the backups shrink almost entirely to the team prior, so these engines are not sensitive to the
QB identity for low-sample backups. #191's QB response profiles flag the same samples as insufficient. This is a
limitation to report, not something to tune.

Commands: `bash research/sunday_w13_2026-12-06/run_qb_conditionals.sh runs/sunday_qb_w13_<stamp> runs/sunday_qb_w13_<stamp>/feeds`

## Dashboards

Built locally (no GitHub Actions): `python3 -m dashboard.build` -> `dashboard/site/index.html` (14 games; not committed,
per dashboard/README). Engine feeds on the board: 11 Sunday games from #199 plus BUF-NE from this run. KC-LA has
its own scenario tables in `research/thursday_kc_la_2026-12-03/`.

Re-run every game after official inactives (~90 min before kickoff).
