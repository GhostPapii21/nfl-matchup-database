# Ghost6 health (2026-12-26T01:11:06Z)

Deployment: ghost6 0.1.0, ghost6-graphql/v1, git d121b2c0eb, target github_actions.

## Games

- Awaiting research (no frozen forecast yet): 26 ['2026_16_CIN_IND', '2026_16_WAS_MIN', '2026_16_TB_ATL', '2026_16_CLE_BAL', '2026_16_LAC_MIA', '2026_16_ARI_NO', '2026_16_NE_NYJ', '2026_16_CAR_PIT', '2026_16_TEN_LV', '2026_16_SF_KC', '2026_16_JAX_DAL', '2026_16_NYG_DET', '2026_17_BAL_CIN', '2026_17_WAS_JAX', '2026_17_KC_LAC', '2026_17_NO_ATL', '2026_17_SEA_CAR', '2026_17_IND_CLE', '2026_17_NYG_DAL', '2026_17_BUF_MIA', '2026_17_MIN_NYJ', '2026_17_LA_TB', '2026_17_PIT_TEN', '2026_17_LV_ARI', '2026_17_DET_CHI', '2026_17_PHI_SF']
- Awaiting recall receipt: 14
- Awaiting grading (final, not in native ledger): 18 ['2026_15_SF_LAC', '2026_15_SEA_PHI', '2026_15_CHI_BUF', '2026_15_CIN_CAR', '2026_15_MIA_GB', '2026_15_JAX_HOU', '2026_15_CLE_NYG', '2026_15_BAL_PIT', '2026_15_NO_TB', '2026_15_IND_TEN', '2026_15_ATL_WAS', '2026_15_NYJ_ARI', '2026_15_DAL_LA', '2026_15_DEN_LV', '2026_15_DET_MIN', '2026_15_NE_KC', '2026_16_HOU_PHI', '2026_16_GB_CHI']
- Awaiting film: 18
- Learning complete: 0

## Learning memory

- Lessons persisted 54, recall receipts 7107, applications 206, weeks graded [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13] (evidence `research/learning_memory/ledger.json`)
- Lessons fully verified on all 14 fields: 0 of 107; missing: {'source_plays': 107, 'original_forecast': 107, 'recall_status': 91, 'source_game': 1, 'application_history': 39}
- Ghost6 memory ok=True records={'continuity_marker': 61, 'external_evidence': 3, 'external_lesson': 125, 'lesson_version': 109, 'postgame_experience': 720, 'recall_receipt': 176}

## Continuity

- Verdict: **VERIFIED**; 
- State branch `data/learning-state` exists: True

## Jobs

- no jobs recorded

## Stale data

- `research/learning_memory/ledger.json` last commit 2026-12-13T15:07:47Z (298.1 h) STALE
- `research/positional_memory_2026.json` last commit 2026-12-13T15:07:47Z (298.1 h) STALE
- `data/historical/pbp_log/coverage.json` last commit 2026-12-25T23:30:43Z (1.7 h)
- `dashboard/data` last commit 2026-12-25T02:56:25Z (22.2 h)
- `data/odds_history` last commit 2026-12-24T05:52:30Z (43.3 h)

## GraphQL probes

- schemaVersion: ok (0.7 ms)
- game: ok (1.5 ms)
- relevantLessons: ok (169.5 ms)
- learningStatus: ok (111.3 ms)

## Orphaned intelligence

- ['lesson_chronology', 'team_style_memory']
- Only on unmerged branches: ['research_intake_pr290', 'research_intake_pr291_saints', 'defense_role_cards', 'film_intake_notes', 'week14_highlights']

## Production readiness: NOT READY

- ODDS_API_KEY not_configured in this environment
- YOUTUBE_API_KEY not_configured in this environment
- GEMINI_API_KEY not_configured in this environment
- LEARNING_STATE_TOKEN not_configured in this environment
- XAI_API_KEY not_configured in this environment
- 18 final games not graded in the native ledger
