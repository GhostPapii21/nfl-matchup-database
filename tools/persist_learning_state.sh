#!/usr/bin/env bash
# Persist the learning ledger + lesson store across Render cron runs (refs NFL-98).
# Rico OK Dec 11, 2026 4:41 PM ET. No-cost path: commit-back to branch data/learning-state.
# GitHub Actions passes its own GITHUB_TOKEN as LEARNING_STATE_TOKEN (workflow needs contents: write).
# Needs env var LEARNING_STATE_TOKEN on the Render cron (a fine-grained GitHub token, this repo only,
# Contents: read and write). Without it this script does nothing and says so (exit 0).
# The token is never printed: all git output is passed through a redaction filter.
#   tools/persist_learning_state.sh restore   # before the learning cycle
#   tools/persist_learning_state.sh save      # after the learning cycle
set -uo pipefail
MODE="${1:-}"
BRANCH="${LEARNING_STATE_BRANCH:-data/learning-state}"
REPO_SLUG="${LEARNING_STATE_REPO:-GhostPapii21/nfl-matchup-database}"
FILES=(research/learning_memory/ledger.json learning/lessons_store/lessons_shadow.json learning/lessons_store/registry_fits.json)
# Postgame learning state shared by GitHub Actions (nfl-pbp-log.yml) and the Render cron: per-game state machine,
# learning receipts and the continuity markers each environment writes (tools/verify_durable_store.py).
DIRS=(research/learning_state research/ghost6_state/health)
# The Ghost6 journal is append-only and written by several environments, so its files are merged line by line
# (union, first copy kept) instead of copied over: a copy would delete records another writer committed elsewhere.
JOURNAL=research/ghost6_state/journal
merge_journal() {  # merge_journal SRC_DIR DEST_DIR
  local src="$1" dest="$2" rel
  [ -d "$src" ] || return 0
  while IFS= read -r -d '' f; do
    rel="${f#"$src"/}"
    mkdir -p "$dest/$(dirname "$rel")"
    if [ -f "$dest/$rel" ]; then
      awk 'NF && !seen[$0]++' "$dest/$rel" "$f" > "$dest/$rel.merge" && mv "$dest/$rel.merge" "$dest/$rel"
    else
      cp "$f" "$dest/$rel"
    fi
  done < <(find "$src" -type f -name '*.jsonl' -not -path '*/leases/*' -print0)
}
if [ -z "${LEARNING_STATE_TOKEN:-}" ]; then
  echo "LEARNING_PERSIST=SKIPPED_NO_TOKEN mode=$MODE (set LEARNING_STATE_TOKEN on the cron to persist)"
  exit 0
fi
# LEARNING_STATE_URL is for tests only (a local bare repository); production always uses GitHub.
URL="${LEARNING_STATE_URL:-https://x-access-token:${LEARNING_STATE_TOKEN}@github.com/${REPO_SLUG}.git}"
redact() { sed -e "s#${LEARNING_STATE_TOKEN}#***#g" -e 's#x-access-token:[^@]*@#x-access-token:***@#g'; }
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
git clone -q --depth 1 --branch "$BRANCH" "$URL" "$WORK/state" 2>&1 | redact
case "$MODE" in
  restore)
    if [ -d "$WORK/state/.git" ]; then
      for f in "${FILES[@]}"; do [ -f "$WORK/state/$f" ] && mkdir -p "$(dirname "$f")" && cp "$WORK/state/$f" "$f" && echo "LEARNING_RESTORED $f"; done
      for d in "${DIRS[@]}"; do [ -d "$WORK/state/$d" ] && mkdir -p "$d" && cp -R "$WORK/state/$d/." "$d/" && echo "LEARNING_RESTORED $d/"; done
      [ -d "$WORK/state/$JOURNAL" ] && merge_journal "$WORK/state/$JOURNAL" "$JOURNAL" && echo "LEARNING_RESTORED $JOURNAL/ (merged)"
    else
      echo "LEARNING_RESTORE=NO_STATE_BRANCH_YET ($BRANCH)"
    fi ;;
  save)
    if [ ! -d "$WORK/state/.git" ]; then
      mkdir -p "$WORK/state" && git -C "$WORK/state" init -q && git -C "$WORK/state" checkout -q -b "$BRANCH"
      git -C "$WORK/state" remote add origin "$URL"
    fi
    for f in "${FILES[@]}"; do [ -f "$f" ] && mkdir -p "$WORK/state/$(dirname "$f")" && cp "$f" "$WORK/state/$f"; done
    for d in "${DIRS[@]}"; do
      if [ -d "$d" ]; then
        mkdir -p "$WORK/state/$d"
        cp -R "$d/." "$WORK/state/$d/"
        find "$WORK/state/$d" -type f \( -name "*.lock" -o -name "*.tmp" -o -name "index.sqlite*" \) -delete
      fi
    done
    # SQLite and leases are rebuildable/local; share only the append-only journal records.
    merge_journal "$JOURNAL" "$WORK/state/$JOURNAL"
    find "$WORK/state/$JOURNAL" -type d -name leases -prune -exec rm -rf {} + 2>/dev/null || true
    git -C "$WORK/state" add -A
    if git -C "$WORK/state" diff --cached --quiet; then echo "LEARNING_PERSIST=UNCHANGED"; exit 0; fi
    git -C "$WORK/state" -c user.name="nfl-learning-cron" -c user.email="nfl-learning-cron@users.noreply.github.com" \
      commit -q -m "learning state $(date -u +%FT%TZ) (shadow only, refs NFL-98)"
    PUSH_LOG=$(git -C "$WORK/state" push -q origin "HEAD:refs/heads/$BRANCH" 2>&1); PUSH_RC=$?
    printf '%s\n' "$PUSH_LOG" | redact
    if [ "$PUSH_RC" -eq 0 ]; then
      echo "LEARNING_PERSIST=PUSHED branch=$BRANCH"
    elif printf '%s' "$PUSH_LOG" | grep -qiE "authentication failed|permission|403|denied|invalid username or token"; then
      # The repo is public, so restore (clone) works without a valid token; only the push proves write access.
      echo "LEARNING_PERSIST=AUTH_FAILED branch=$BRANCH (LEARNING_STATE_TOKEN cannot write: needs a fine-grained token for this repo with Contents read and write)"
      exit 4
    else
      echo "LEARNING_PERSIST=PUSH_REJECTED branch=$BRANCH (another environment saved first; the next run restores and saves again)"
      exit 3
    fi ;;
  *) echo "usage: $0 restore|save"; exit 2 ;;
esac
