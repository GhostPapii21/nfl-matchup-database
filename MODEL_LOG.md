# MODEL_LOG

Every model version scored for game sides: features, training window, scores. The champion is the model in use;
challengers replace it only by beating it out of sample on CLV and log loss over a meaningful sample (CLAUDE.md).

## Champion: market (de-vigged Pinnacle / closing line), `betmath.blend_log_odds` weight 0

## Scored challengers

| Date | Model | Features | Training | Test window | Margin MAE (close 9.49) | Log loss minus market | CLV at open | Status |
| --- | --- | --- | --- | --- | ---: | --- | --- | --- |
| 2026-12-06 | nfelo (external, pre-kickoff) | Elo + QB + HFA + market regression | nfelo's own | 2024-2026, 646 games | 9.79 (close 9.64) | +0.008 (+0.002, +0.014) | n/a | Rejected (H2) |
| 2026-12-06 | sim_v7 `gr`, raw | last 8 games of drives per team | none | Dec 2021-Nov 2026, 1,358 games | 10.75 | +0.083 (+0.062, +0.104) | +0.09 pts | Rejected (H3) |
| 2026-12-06 | sim_v7 `gr`, recalibrated | as above + walk-forward OLS (HFA ~2.0, slope ~0.6) | games before each season | Dec 2021-Nov 2026, 1,358 games | 10.32 | +0.053 (+0.038, +0.067) | +0.16 to +0.22 pts, fading | Rejected as a side model; feature candidate (H3) |

Details: research/external_models/nfelo/README.md, research/external_models/our_gr_vs_nfelo/README.md.
