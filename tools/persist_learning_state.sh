#!/usr/bin/env bash
# Persist the learning ledger + lesson store across Render cron runs (refs NFL-98).
# Rico OK Dec 11, 2026 4:41 PM ET. No-cost path: commit-back to branch data/learning-state.
# GitHub Actions passes its own GITHUB_TOKEN as LEARNING_STATE_TOKEN (workflow needs contents: write).
# Needs env var LEARNING_STATE_TOKEN on the Render cron (a fine-grained GitHub token, this repo only,
# Contents: read and write). Without it this script fails closed instead of reporting successful persistence.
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
    mkdir -p "$dest/$(dirname "$rel")" || return 3
    if [ -f "$dest/$rel" ]; then
      awk 'NF && !seen[$0]++' "$dest/$rel" "$f" > "$dest/$rel.merge" && mv "$dest/$rel.merge" "$dest/$rel" || return 3
    else
      cp "$f" "$dest/$rel" || return 3
    fi
  done < <(find "$src" -type f -name '*.jsonl' -not -path '*/leases/*' -print0)
}
# Game bundles (tools/ghost6_game_bundle.py) are write-once. save only adds files; a different copy of a saved file is
# refused. restore does not bring them all back: `python -m tools.ghost6_game_bundle fetch --game-id ID` gets one game.
ARTIFACTS=game_artifacts
add_artifacts() {  # add_artifacts SRC_DIR DEST_DIR
  local src="$1" dest="$2" rel
  [ -d "$src" ] || return 0
  while IFS= read -r -d '' f; do
    rel="${f#"$src"/}"
    if [ -f "$dest/$rel" ]; then
      cmp -s "$f" "$dest/$rel" || { echo "LEARNING_PERSIST=ARTIFACT_IMMUTABLE_CONFLICT $rel"; return 3; }
    else
      mkdir -p "$dest/$(dirname "$rel")" && cp "$f" "$dest/$rel" || return 3
    fi
  done < <(find "$src" -type f -path '*/runs/*' -print0)
}
if [ -z "${LEARNING_STATE_TOKEN:-}" ]; then
  echo "LEARNING_PERSIST=MISSING_TOKEN mode=$MODE (set LEARNING_STATE_TOKEN on the cron to persist)"
  exit 4
fi
# LEARNING_STATE_URL is for tests only (a local bare repository); production always uses GitHub.
URL="${LEARNING_STATE_URL:-https://x-access-token:${LEARNING_STATE_TOKEN}@github.com/${REPO_SLUG}.git}"
redact() { sed -e "s#${LEARNING_STATE_TOKEN}#***#g" -e 's#x-access-token:[^@]*@#x-access-token:***@#g'; }
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
# Keep the observed state commit across the separate restore/save processes.
# A clone at save time alone is not a guard: it can accept a stale local file
# as a new fast-forward commit after a different writer has updated the branch.
BASE_FILE=.learning-state-restored-base
LEDGER_STAMP=.learning-state-restored-ledger
if [ "$MODE" = restore ]; then rm -f "$BASE_FILE" "$LEDGER_STAMP" || exit 3; fi
if git clone -q --depth 1 --branch "$BRANCH" "$URL" "$WORK/state" 2>&1 | redact; then
  OBSERVED=$(git -C "$WORK/state" rev-parse HEAD) || exit 3
else
  # Never confuse authentication/transient clone failures with a missing ref.
  git ls-remote --exit-code "$URL" "refs/heads/$BRANCH" 2>&1 | redact >/dev/null
  remote_rc=${PIPESTATUS[0]}
  if [ "$remote_rc" -ne 2 ]; then
    echo "LEARNING_PERSIST=STATE_READ_FAILED mode=$MODE branch=$BRANCH"
    exit 3
  fi
  OBSERVED=absent
fi
case "$MODE" in
  restore)
    if [ -d "$WORK/state/.git" ]; then
      for f in "${FILES[@]}"; do
        if [ -f "$WORK/state/$f" ]; then
          mkdir -p "$(dirname "$f")" && cp "$WORK/state/$f" "$f" || exit 3
          if [ "$f" = "research/learning_memory/ledger.json" ]; then
            CHECKSUM=$(sha256sum "$f") || exit 3
            printf "%s %s\n" "$OBSERVED" "${CHECKSUM%% *}" > "$LEDGER_STAMP" || exit 3
          fi
          echo "LEARNING_RESTORED $f"
        fi
      done
      for d in "${DIRS[@]}"; do
        if [ -d "$WORK/state/$d" ]; then
          mkdir -p "$d" && cp -R "$WORK/state/$d/." "$d/" || exit 3
          echo "LEARNING_RESTORED $d/"
        fi
      done
      if [ -d "$WORK/state/$JOURNAL" ]; then
        merge_journal "$WORK/state/$JOURNAL" "$JOURNAL" || exit 3
        echo "LEARNING_RESTORED $JOURNAL/ (merged)"
      fi
    else
      echo "LEARNING_RESTORE=NO_STATE_BRANCH_YET ($BRANCH)"
    fi
    printf "%s %s %s\n" "$REPO_SLUG" "$BRANCH" "$OBSERVED" > "$BASE_FILE" || exit 3 ;;
  save)
    if ! read -r RESTORED_REPO RESTORED_BRANCH RESTORED_SHA < "$BASE_FILE" ||
        [ "$RESTORED_REPO" != "$REPO_SLUG" ] || [ "$RESTORED_BRANCH" != "$BRANCH" ]; then
      echo "LEARNING_PERSIST=RESTORE_REQUIRED branch=$BRANCH"
      exit 3
    fi
    if [ "$RESTORED_SHA" != "$OBSERVED" ]; then
      echo "LEARNING_PERSIST=STALE_RESTORE branch=$BRANCH restored=$RESTORED_SHA observed=$OBSERVED"
      exit 3
    fi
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
    add_artifacts "$ARTIFACTS" "$WORK/state/$ARTIFACTS" || exit 3
    # SQLite and leases are rebuildable/local; share only the append-only journal records.
    merge_journal "$JOURNAL" "$WORK/state/$JOURNAL" || exit 3
    find "$WORK/state/$JOURNAL" -type d -name leases -prune -exec rm -rf {} + 2>/dev/null || true
    git -C "$WORK/state" add -A
    if git -C "$WORK/state" diff --cached --quiet; then echo "LEARNING_PERSIST=UNCHANGED"; exit 0; fi
    git -C "$WORK/state" -c user.name="nfl-learning-cron" -c user.email="nfl-learning-cron@users.noreply.github.com" \
      commit -q -m "learning state $(date -u +%FT%TZ) (shadow only, refs NFL-98)"
    PUSH_LOG=$(git -C "$WORK/state" push -q origin "HEAD:refs/heads/$BRANCH" 2>&1); PUSH_RC=$?
    printf '%s\n' "$PUSH_LOG" | redact
    if [ "$PUSH_RC" -eq 0 ]; then
      echo "LEARNING_PERSIST=PUSHED branch=$BRANCH"
      # No second save may reuse the pre-save baseline.
      rm -f "$BASE_FILE" "$LEDGER_STAMP"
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
