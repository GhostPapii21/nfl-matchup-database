"""Keep Render receipts source-bound, experimental and all-method complete."""
import json
import pytest
from tools.emit_monday_research_summary import generate

def test_emit_three_sources_only_when_every_engine_has_market_rows(tmp_path):
    g="2026_12_CAR_TB"
    d=[]
    for dirname,suffix,engine in [("sim",".sim_v7.json","mc"),("sp",".sp.json","sp"),("dooe",".dooe.json","V3_dynamic")]:
        folder=tmp_path/dirname
        folder.mkdir()
        row={"scenario":"unconditional","player_id":"WR001","player_name":"Test WR",
             "team":"CAR","market":"rec_yds","method":engine,
             "trial_count":100000,"distribution":{"mean":41,"p50":38,"p90":81}}
        if engine=="sp":row["mode"]="matchup"
        (folder/f"{g}{suffix}").write_text(json.dumps({"meta":{"projection_ready":False},"unconditional_records":[row]} if engine=="mc" else {"meta":{"projection_ready":False},"records":[row]}))
        d.append(folder)
    result=generate(g,*d)
    assert result["projection_ready"] is False
    assert result["pricing_freshness_certified"] is False
    assert result["n_player_markets"]==3
    assert {row["engine"] for row in result["rows"]}=={"sim_v7","sp","dooe"}
    (d[2]/f"{g}.dooe.json").unlink()
    with pytest.raises(FileNotFoundError):
        generate(g,*d)
