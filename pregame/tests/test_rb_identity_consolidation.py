import pandas as pd
from pregame.metrics import offense_players

def test_robinsons_aliases_keep_distinct_ids():
    rows=[]
    for game,pid,name,yards in [
        ("g1","00-0038542","Bi.Robinson",20),
        ("g2","00-0038542","B.Robinson",30),
        ("g2","00-0037746","Br.Robinson",7),
    ]:
        rows.append(dict(game_id=game,posteam="ATL",tgt=1,carry=1,air=0,
            yardline_100=15,receiver_player_id=pid,receiver_player_name=name,
            rec_pos="RB",cmp=1,rec_credit_yds=4,pass_td=0,xpl_pass=0,
            rusher_player_id=pid,rusher_player_name=name,rush_pos="RB",
            scramble=0,rush_yds=yards,rush_credit_yds=yards,rush_td=0,
            dropback=0,passer_player_id=None,passer_player_name=None))
    p=pd.DataFrame(rows)
    games=pd.DataFrame({"game_id":["g1","g2"],"week":[1,2]})
    out=offense_players(p,"ATL",["g1","g2"],games)
    rush={r["player_id"]:r for r in out["rushers"]}
    rec={r["player_id"]:r for r in out["receivers"]}
    assert len(out["rushers"])==len(out["receivers"])==2
    assert rush["00-0038542"]["carries"]==2
    assert rush["00-0038542"]["yards"]==50
    assert rush["00-0038542"]["yards_per_carry"]==25
    assert rush["00-0038542"]["games"]==2
    assert rush["00-0037746"]["yards"]==7
    assert rec["00-0038542"]["targets"]==2
    assert rec["00-0037746"]["targets"]==1
    assert abs(sum(r["carry_share"] for r in rush.values())-1)<1e-9
