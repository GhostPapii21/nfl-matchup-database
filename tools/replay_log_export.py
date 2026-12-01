"""Portable, verifiable transfer of historical replay rows from ephemeral Render.

Printed receipt/chunks are machine-readable logs, not source secrets or
current book prices. Reassembling all chunks + source hash is mandatory
before including replay rows in a calibration dataset.
"""
import hashlib
import json

PREFIX="HISTORICAL_REPLAY_CHUNK "
RECEIPT="HISTORICAL_REPLAY_CHUNK_MANIFEST "
CHUNK_ROWS=18

def canonical(rows):
    return json.dumps(rows,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8")

def emit(game_id,kind,rows,cutoff,model,source_sha,sim_sha):
    if not rows:raise ValueError("zero replay rows")
    blob=canonical(rows)
    sha=hashlib.sha256(blob).hexdigest()
    chunks=[rows[i:i+CHUNK_ROWS] for i in range(0,len(rows),CHUNK_ROWS)]
    header={"game_id":game_id,"kind":kind,"source_cutoff":cutoff,"model":model,
       "source_sha256":source_sha,"simulation_sha256":sim_sha,
       "records_sha256":sha,"rows":len(rows),"chunks":len(chunks),
       "max_rows_per_chunk":CHUNK_ROWS,"complete":True}
    print(RECEIPT+json.dumps(header,separators=(",",":")),flush=True)
    for i,records in enumerate(chunks):
        print(PREFIX+json.dumps({"game_id":game_id,"records_sha256":sha,
            "index":i,"chunk_count":len(chunks),"rows":records},
            separators=(",",":"),allow_nan=False),flush=True)
    return header

def validate(manifest,parts):
    if len(parts)!=manifest["chunks"]:raise ValueError("missing replay log chunks")
    byid={}
    for part in parts:
        if (part["game_id"]!=manifest["game_id"] or
            part["records_sha256"]!=manifest["records_sha256"] or
            part["chunk_count"]!=manifest["chunks"]):raise ValueError("replay log provenance mismatch")
        if part["index"] in byid:raise ValueError("duplicate chunk")
        byid[part["index"]]=part["rows"]
    if sorted(byid)!=list(range(manifest["chunks"])):
        raise ValueError("replay log sequence incomplete")
    records=[row for i in sorted(byid) for row in byid[i]]
    if len(records)!=manifest["rows"]:raise ValueError("replay log row count mismatch")
    if hashlib.sha256(canonical(records)).hexdigest()!=manifest["records_sha256"]:
        raise ValueError("replay log checksum mismatch")
    return records
