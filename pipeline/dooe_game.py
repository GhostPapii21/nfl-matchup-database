"""Research-only per-game adapter; no frozen outputs are modified."""
import argparse
import json
from pathlib import Path
from datetime import date

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--game",required=True)
    p.add_argument("--input",required=True,type=Path)
    p.add_argument("--cutoff",required=True)
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--n",type=int,default=100000)
    p.add_argument("--seed",type=int,default=20261129)
    a=p.parse_args()
    date.fromisoformat(a.cutoff)
    if a.n<100000:
        p.error("requires 100000 trials")
    doc=json.loads(a.input.read_text())
    if doc["meta"]["game"]["game_id"]!=a.game:
        p.error("game mismatch")
    from engines.dooe import slate, models
    from engines.spatial.build import Context
    import numpy as np
    a.out.mkdir(parents=True,exist_ok=True)
    ctx=Context(a.cutoff)
    fits={"coach":models.fit(a.cutoff,coach_mode="coach"),
          "nopers":models.fit(a.cutoff,coach_mode="coach",use_personnel=False)}
    lats={k:models.latent_cov(a.cutoff,v) for k,v in fits.items()}
    keep=a.out/"trials"
    receipt=slate.run_game(a.game,str(a.input),a.n,a.seed,str(a.out),ctx,fits,lats,str(keep),cutoff=a.cutoff)
    snapshots={}
    for variant in receipt["variants"]:
        with np.load(keep/f"{a.game}.{variant}.npz",allow_pickle=False) as arr:
            snapshots[variant]={}
            for tm in (receipt["home"],receipt["away"]):
                x=arr[f"{tm}|targets"]
                snapshots[variant][tm]={"targets":slate.summarize(x),
                    "possessions":slate.summarize(arr[f"{tm}|possessions"]),
                    "plays":slate.summarize(arr[f"{tm}|plays"]),
                    "dropbacks":slate.summarize(arr[f"{tm}|dropbacks"]),
                    "designed":slate.summarize(arr[f"{tm}|designed"])}
    (a.out/f"{a.game}.opportunity.json").write_text(json.dumps({"game_id":a.game,"cutoff":a.cutoff,"projection_ready":False,"variants":snapshots},indent=2))
if __name__=="__main__":
    main()
