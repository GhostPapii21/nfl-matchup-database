# Walk-forward (wk14+) — refs NFL-98/99/100, shadow only

Frozen prereg: PREREG_WALK_FORWARD_WK14.json. Body sha256 640064d0b46e49d1020e2b615817c0d809b331aeed774528e991d3ce72ab2852. Frozen 2026-12-10 09:35:00 EST; git commit 9085786a pushed 09:35 ET, before TNF MIN@NE (8:15 PM ET).
364 predictions cover all 575 quarantined lessons (361 data + 214 film). Film lessons are graded through the team/topic prediction that lists their lesson_id.

Grade with: python3 wf_grade.py
- Downloads the free nflverse pbp, FTN and roster files plus nfldata games.csv.
- Refuses to run if the prereg or wf_metrics.py hash changed.
- Output: results/WF_GRADE_<date>.json/.md. Interim through wk17, FINAL after wk18.

Pass rule: a topic's hit rate must be >= 0.60 with one-sided binomial p <= 0.10. League predictions must hold with their minimum samples. Passing only makes a lesson eligible for Rico's approval; nothing auto-applies.

Suggested routine (not created): Tuesdays ~10 AM ET, Dec 15 through Jan 12 (after MNF and the nflverse refresh). Run wf_grade.py and post the .md summary to NFL-98.

Smoke test: --dry-run-week 10,11,12,13 ran end to end on Dec 10. It overlaps the baseline in-sample, so it is NOT evidence; DRYRUN result files are not committed.

## Charting addendum
PREREG_ADDENDUM_CHARTING_WK14.json, body sha256 ee0caea5796f67177fe566514608f5e214143af5d2786823c484c11eea4cc212, frozen 2026-12-10 12:37:27 EST (before MIN@NE 8:15 PM ET). 31 predictions from 42 charting lessons over 5 charted games. Grade with wf_grade_charting.py after the same weeks. Shadow only; passing only makes lessons eligible for Rico's approval.
