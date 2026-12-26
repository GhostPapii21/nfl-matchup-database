# Ghost6 health (2026-12-26T09:55:32Z)

Deployment: ghost6 0.1.0, ghost6-graphql/v1, git c797cf49c4, target github_actions.

## Games

- Awaiting research (no frozen forecast yet): 27 ['2026_16_CIN_IND', '2026_16_WAS_MIN', '2026_16_TB_ATL', '2026_16_CLE_BAL', '2026_16_LAC_MIA', '2026_16_ARI_NO', '2026_16_NE_NYJ', '2026_16_CAR_PIT', '2026_16_TEN_LV', '2026_16_SF_KC', '2026_16_JAX_DAL', '2026_16_NYG_DET', '2026_17_BAL_CIN', '2026_17_WAS_JAX', '2026_17_KC_LAC', '2026_17_NO_ATL', '2026_17_SEA_CAR', '2026_17_IND_CLE', '2026_17_NYG_DAL', '2026_17_BUF_MIA', '2026_17_MIN_NYJ', '2026_17_LA_TB', '2026_17_PIT_TEN', '2026_17_LV_ARI', '2026_17_DET_CHI', '2026_17_PHI_SF', '2026_17_DEN_NE']
- Awaiting recall receipt: 15
- Awaiting grading (final, not in native ledger): 19 ['2026_15_SEA_PHI', '2026_15_CHI_BUF', '2026_15_CIN_CAR', '2026_15_MIA_GB', '2026_15_JAX_HOU', '2026_15_CLE_NYG', '2026_15_BAL_PIT', '2026_15_NO_TB', '2026_15_IND_TEN', '2026_15_ATL_WAS', '2026_15_NYJ_ARI', '2026_15_DAL_LA', '2026_15_DEN_LV', '2026_15_DET_MIN', '2026_15_NE_KC', '2026_16_HOU_PHI', '2026_16_GB_CHI', '2026_16_BUF_DEN', '2026_16_LA_SEA']
- Awaiting film: 19
- Learning complete: 0

## Learning memory

- Lessons persisted 54, recall receipts 7107, applications 206, weeks graded [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13] (evidence `research/learning_memory/ledger.json`)
- Lessons fully verified on all 14 fields: 0 of 107; missing: {'source_plays': 107, 'original_forecast': 107, 'recall_status': 91, 'source_game': 1, 'application_history': 39}
- Ghost6 memory ok=True records={'continuity_marker': 62, 'external_evidence': 3, 'external_lesson': 125, 'lesson_version': 109, 'postgame_experience': 732, 'recall_receipt': 176}

## Continuity

- Verdict: **VERIFIED**; 
- State branch `data/learning-state` exists: True

## Jobs

- no jobs recorded

## Stale data

- `research/learning_memory/ledger.json` last commit 2026-12-13T18:36:37Z (303.3 h) STALE
- `research/positional_memory_2026.json` last commit 2026-12-13T18:36:37Z (303.3 h) STALE
- `data/historical/pbp_log/coverage.json` last commit 2026-12-26T04:32:37Z (5.4 h)
- `dashboard/data` last commit 2026-12-25T02:56:25Z (31.0 h)
- `data/odds_history` last commit 2026-12-24T05:52:30Z (52.1 h)

## GraphQL probes

- schemaVersion: ok (0.9 ms)
- game: ok (1.7 ms)
- relevantLessons: ok (166.2 ms)
- learningStatus: ok (126.2 ms)

## Orphaned intelligence

- ['lesson_chronology', 'team_style_memory']
- Only on unmerged branches: ['research_intake_pr290', 'research_intake_pr291_saints', 'defense_role_cards', 'film_intake_notes', 'week14_highlights']

## Production readiness: NOT READY

- ODDS_API_KEY not_configured in this environment
- YOUTUBE_API_KEY not_configured in this environment
- GEMINI_API_KEY not_configured in this environment
- LEARNING_STATE_TOKEN not_configured in this environment
- XAI_API_KEY not_configured in this environment
- 19 final games not graded in the native ledger
