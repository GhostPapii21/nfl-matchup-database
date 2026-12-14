# Ghost6 health (2026-12-14T16:58:06Z)

Deployment: ghost6 0.1.0, ghost6-graphql/v1, git 11657d39f1, target local.

## Games

- Awaiting research (no frozen forecast yet): 16 ['2026_15_SF_LAC', '2026_15_SEA_PHI', '2026_15_CHI_BUF', '2026_15_CIN_CAR', '2026_15_MIA_GB', '2026_15_JAX_HOU', '2026_15_CLE_NYG', '2026_15_BAL_PIT', '2026_15_NO_TB', '2026_15_IND_TEN', '2026_15_ATL_WAS', '2026_15_NYJ_ARI', '2026_15_DAL_LA', '2026_15_DEN_LV', '2026_15_DET_MIN', '2026_15_NE_KC']
- Awaiting recall receipt: 17
- Awaiting grading (final, not in native ledger): 14 ['2026_14_MIN_NE', '2026_14_TB_BAL', '2026_14_NO_CAR', '2026_14_ATL_CLE', '2026_14_TEN_DET', '2026_14_CHI_MIA', '2026_14_DEN_NYJ', '2026_14_IND_PHI', '2026_14_HOU_WAS', '2026_14_KC_CIN', '2026_14_LAC_LV', '2026_14_NYG_SEA', '2026_14_LA_SF', '2026_14_BUF_GB']
- Awaiting film: 27
- Learning complete: 0

## Learning memory

- Lessons persisted 54, recall receipts 7107, applications 206, weeks graded [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13] (evidence `research/learning_memory/ledger.json`)
- Lessons fully verified on all 14 fields: 0 of 54; missing: {'source_plays': 54, 'original_forecast': 54, 'recall_status': 38, 'source_game': 1, 'application_history': 2}
- Ghost6 memory ok=True records={'external_evidence': 3, 'external_lesson': 8, 'lesson_version': 54}

## Continuity

- Verdict: **UNVERIFIED**; no marker from GitHub Actions has been merged into this memory; no marker from Render has been merged into this memory (Render has never persisted state)
- State branch `data/learning-state` exists: False

## Jobs

- no jobs recorded

## Stale data

- `research/learning_memory/ledger.json` last commit 2026-12-13T14:37:40Z (26.3 h)
- `research/positional_memory_2026.json` last commit 2026-12-13T14:45:08Z (26.2 h)
- `data/historical/pbp_log/coverage.json` last commit 2026-12-14T14:57:47Z (2.0 h)
- `dashboard/data` last commit 2026-12-14T15:08:27Z (1.8 h)
- `data/odds_history` last commit 2026-12-12T19:01:50Z (45.9 h)

## GraphQL probes

- schemaVersion: ok (1.0 ms)
- game: ok (1.2 ms)
- relevantLessons: ok (218.8 ms)
- learningStatus: ok (89.3 ms)

## Orphaned intelligence

- ['lesson_chronology', 'team_style_memory']
- Only on unmerged branches: ['research_intake_pr290', 'research_intake_pr291_saints', 'defense_role_cards', 'film_intake_notes', 'week14_highlights']

## Production readiness: NOT READY

- GitHub<->Render continuity unverified: no marker from GitHub Actions has been merged into this memory; no marker from Render has been merged into this memory (Render has never persisted state)
- ODDS_API_KEY placeholder in this environment
- YOUTUBE_API_KEY not_configured in this environment
- GEMINI_API_KEY not_configured in this environment
- LEARNING_STATE_TOKEN not_configured in this environment
- XAI_API_KEY not_configured in this environment
- 14 final games not graded in the native ledger
