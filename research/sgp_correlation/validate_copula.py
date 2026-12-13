"""Does a Gaussian copula built from PAIRWISE tetrachoric correlations reproduce the empirical 3-leg joint? (research only)
For each triple: take rows where all three events are valid, estimate each pair's latent rho from (pA, pB, pAB) in those rows,
simulate the copula, and compare the predicted joint probability with the observed one. Big gaps mean pairwise factors
cannot be chained into a slip price (supports the 'estimate the joint directly' rule)."""
import json, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from research.sgp_correlation import empirical_corr as ec
from research.sgp_correlation import correlation as C

def main():
    games = ec.pd.read_csv(ec.NV / "games.csv")
    p = ec.load_pbp(); w = ec.attach_opp(ec.tier_events(ec.build_wide(ec.player_games(p), ec.team_games(p, games))))
    E = lambda r, s, t: f"ev_{r}_{s}_{t}"; t = "med"
    triples = [
        ("QB1 pass yds x R1 rec yds x R2 rec yds", [E("QB1", "pass_yds", t), E("R1", "rec_yds", t), E("R2", "rec_yds", t)]),
        ("QB1 pass yds x R1 rec yds x game total over", [E("QB1", "pass_yds", t), E("R1", "rec_yds", t), "ev_game_total_over"]),
        ("R1 rec yds x R2 rec yds x game total over", [E("R1", "rec_yds", t), E("R2", "rec_yds", t), "ev_game_total_over"]),
        ("R1 rec yds x team pass attempts x game total over", [E("R1", "rec_yds", t), "ev_t_pass_att_med", "ev_game_total_over"]),
        ("RB1 rush yds x team win x game total under", [E("RB1", "rush_yds", t), "ev_team_win", "ev_game_total_under"]),
        ("RB1 rush yds x team win x RB1 anytime TD", [E("RB1", "rush_yds", t), "ev_team_win", "ev_RB1_td"]),
        ("R1 rec yds x R1 receptions x QB1 pass yds", [E("R1", "rec_yds", t), E("R1", "rec", t), E("QB1", "pass_yds", t)]),
        ("RB1 rush yds x team win x R1 rec yds (floor)", [E("RB1", "rush_yds", "floor"), "ev_team_win", E("R1", "rec_yds", "floor")]),
    ]
    out = []
    for name, cols in triples:
        d = w[cols].dropna(); X = d.to_numpy(float); n = len(d); m = X.mean(0)
        R = np.eye(3)
        for i in range(3):
            for j in range(i + 1, 3):
                R[i, j] = R[j, i] = C.tetrachoric_rho(m[i], m[j], (X[:, i] * X[:, j]).mean())
        pred = C.gaussian_copula_joint(m, R)
        obs = float(X.prod(1).mean()); ind = float(np.prod(m))
        out.append({"name": name, "n": int(n), "p_marginals": [round(float(x), 4) for x in m], "pairwise_latent_rho": [round(R[0, 1], 3), round(R[0, 2], 3), round(R[1, 2], 3)],
                    "observed_joint": round(obs, 4), "copula_pred_joint": round(pred["p_joint"], 4), "independent": round(ind, 4),
                    "observed_lift": round(obs / ind, 3), "copula_lift": round(pred["p_joint"] / ind, 3), "copula_error_pct_of_observed": round(100 * (pred["p_joint"] - obs) / obs, 1)})
        print(out[-1]["name"], out[-1]["observed_lift"], out[-1]["copula_lift"], out[-1]["copula_error_pct_of_observed"])
    (Path(__file__).parent / "data/copula_validation.json").write_text(json.dumps({"note": __doc__.split("\n")[0], "in_sample": True, "triples": out}, indent=1))

if __name__ == "__main__":
    main()
