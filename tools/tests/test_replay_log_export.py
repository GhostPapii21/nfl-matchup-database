import hashlib
import pytest
from tools.replay_log_export import canonical,validate,CHUNK_ROWS

def sample():
    rows=[{"game_id":"2024_09_CHI_ARI","market":"rec_yds","player_id":str(i),
            "p_at_least":i/53,"event_occurred":i%2}
          for i in range(50)]
    h=hashlib.sha256(canonical(rows)).hexdigest()
    parts=[{"game_id":"2024_09_CHI_ARI","records_sha256":h,
            "index":i,"chunk_count":3,"rows":rows[i*CHUNK_ROWS:(i+1)*CHUNK_ROWS]}
           for i in range(3)]
    return {"game_id":"2024_09_CHI_ARI","records_sha256":h,
            "chunks":3,"rows":len(rows)},parts,rows

def test_complete_chunk_transfer_reconstructs_original():
    m,p,r=sample()
    assert validate(m,p)==r

def test_missing_duplicate_or_corrupt_chunks_refused():
    m,p,r=sample()
    with pytest.raises(ValueError,match="missing"):
        validate(m,p[:-1])
    with pytest.raises(ValueError,match="duplicate"):
        validate(m,[p[0],p[0],p[2]])
    bad=[dict(z) for z in p]
    bad[0]["rows"]=[dict(bad[0]["rows"][0],event_occurred=9)]+bad[0]["rows"][1:]
    with pytest.raises(ValueError,match="checksum"):
        validate(m,bad)
