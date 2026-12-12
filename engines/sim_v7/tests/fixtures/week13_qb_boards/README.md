# Immutable original test boards

These are byte-exact decompressions of the corresponding `dashboard/data/<game_id>.json`
Git blobs at commit `8c36c8662b701fdec6eb0815f1e0f1a0be417c68`. Recreate with
`git show <commit>:dashboard/data/<game_id>.json | gzip -n -9`. The fixture
verifies each original Git blob identity before passing the unmodified bytes into
the CLI's normal board load. Only the board file read is replaced.

The three Week 13 originals match the scenario manifests' Dec 1 11:05:31 UTC
roster retrieval metadata and SHA; the later live dashboard files need not.
NO–CIN is a historical board pinned for reproducibility, not a new pregame lock
or evidence of prospective forecast publication.
