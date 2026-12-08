from types import SimpleNamespace

from engines.dooe import slate


def test_rss_mb_converts_macos_bytes(monkeypatch):
    monkeypatch.setattr(slate.resource, "getrusage", lambda _: SimpleNamespace(ru_maxrss=1_572_864_000))
    monkeypatch.setattr(slate.sys, "platform", "darwin")
    assert slate.rss_mb() == 1500


def test_rss_mb_converts_linux_kilobytes(monkeypatch):
    monkeypatch.setattr(slate.resource, "getrusage", lambda _: SimpleNamespace(ru_maxrss=1_536_000))
    monkeypatch.setattr(slate.sys, "platform", "linux")
    assert slate.rss_mb() == 1500
