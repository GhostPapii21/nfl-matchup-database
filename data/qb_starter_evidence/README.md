# Starting quarterback evidence

One file per game, added when a club names a starter the depth chart does not show. Every row carries its own source URL, publication time, retrieval time and page hash. Added by pull request 379.

`engines/sim_v7/starter_evidence.py` loads and checks these files. `engines/sim_v7/qb_resolver.py` decides whether a row counts for a given forecast time. Never edit a row after kickoff.
