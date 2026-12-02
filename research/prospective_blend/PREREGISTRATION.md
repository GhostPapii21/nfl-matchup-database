# Pre-registration: QDRE-N + DOOE Eq D 50/50 dropback-outcome blend

Frozen 2026-12-02 11:46 UTC (6:46 AM ET). The first Week 13 kickoff is Thursday 2026-12-03 at 8:15 PM ET. The git commit that adds this file is the public timestamp.

**Why it is a new candidate.** The blend was noticed only after the 2026 weeks 4–12 block had been looked at (eval +0.0012 nats per dropback, 90% CI +0.0002 to +0.0022; dev +0.0006, not significant). Choosing it after seeing that block makes that block unusable as evidence for it, so the blend needs a period nobody has seen.

**Candidate**
- p = 0.5 · DOOE Eq D + 0.5 · QDRE-N, over three classes: pass (target, untargeted or throwaway), sack, scramble.
- The settings are fixed in `engines/prospective/blend_qdre_dooe.py`: k_n = 50; pressure MParams(k=50, half_life=365, off=qb_id); DOOE `models.fit(cutoff, use_personnel=False)` with its defaults.

**Baseline:** DOOE Eq D alone, the model the simulation uses today.

**Evaluation period:** 2026 weeks 13, 14, 15 and 16, scored together as one pooled block. For each week:
- The models are fitted only on plays before that week's first kickoff.
- The fitted parameters are saved to `research/prospective_blend/2026_wkNN/` with sha256 hashes, before kickoff.
- `score` reads only those frozen files.
- It reports any code file whose hash has changed since the freeze.

**Metric:** 3-class log loss per dropback. Uncertainty is a paired game-level bootstrap: B=2000 resamples, seed 7, 90% interval.

**Decision rule:** the blend replaces DOOE Eq D only if the pooled 90% interval of (DOOE loss − blend loss) over weeks 13–16 is entirely above 0. Otherwise it stays out. Single weeks are reported but never trigger a change. There will be no retuning of weights, shrinkage or features after any outcome has been seen. Any change makes it a new candidate with a new pre-registration.

**Pipeline check, not evidence.** The same freeze and score code run on Week 12 (cutoff 2026-11-26, 1,037 dropbacks, 15 games) gave:

| | Gain vs DOOE | 90% CI |
|---|---|---|
| Blend | −0.0025 | −0.0062 to +0.0012 |
| QDRE-N | −0.0082 | |

Week 12 is inside the block that was already examined, so it only shows that the pipeline runs.

**Commands**
```
python -m engines.prospective.blend_qdre_dooe freeze --season 2026 --week 14 --cutoff <first wk14 kickoff date> --out research/prospective_blend/2026_wk14
python -m engines.prospective.blend_qdre_dooe score --frozen research/prospective_blend/2026_wk1{3,4,5,6} --out research/prospective_blend/score_wk13_16.json
```
