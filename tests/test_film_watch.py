import json

from engines.film_watch import highlight_queue, watch_status

ROOT_MANIFEST = __import__("pathlib").Path(__file__).resolve().parents[1] / "research" / "film_archive" / "manifest.json"


def test_queue_is_one_highlight_per_game_inside_weeks_1_to_9():
    queue = highlight_queue(ROOT_MANIFEST)
    assert len(queue) == 58
    assert len({row["game_id"] for row in queue}) == 58
    assert {int(row["week"]) for row in queue} <= set(range(1, 10))


def test_watch_record_is_shadow_only(tmp_path, monkeypatch):
    import engines.film_watch as film_watch

    asset = {
        "game_id": "2026_08_ATL_TB",
        "week": 8,
        "teams": "ATL@TB",
        "asset_name": "clip.mp4",
        "sha256": "deadbeef",
        "duration_sec": 60,
        "release_tag": "nfl-2026-film",
        "type": "highlight",
    }

    def fake_download(asset, cache_dir):
        return tmp_path / "clip.mp4"

    def fake_extract(video, duration, dest, n=8):
        dest.mkdir(parents=True, exist_ok=True)
        path = dest / "frame_00.jpg"
        path.write_bytes(b"\xff\xd8" + b"x" * 1200)
        return [{"t": 12.5, "path": path, "sha256": "framehash"}]

    monkeypatch.setattr(film_watch, "download", fake_download)
    monkeypatch.setattr(film_watch, "extract_frames", fake_extract)
    row = film_watch.watch_asset(asset, tmp_path, tmp_path / "watched", poster=lambda content: "Scorebug readable: 0 to 3.")
    assert row["watched"] is True
    assert row["audio_heard"] is False
    assert row["projection_ready"] is False
    assert row["lesson_written"] is False
    assert row["weights_changed"] is False
    saved = json.loads((tmp_path / "watched" / "2026_08_ATL_TB.json").read_text())
    assert saved["observation"] == "Scorebug readable: 0 to 3."
    status = watch_status(ROOT_MANIFEST, tmp_path / "watched")
    assert "2026_08_ATL_TB" in status["watched_game_ids"]
    assert status["unwatched_game_ids"]
    assert status["projection_ready"] is False
