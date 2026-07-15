"""Tests für den dateibasierten JSON-Cache."""

from cache import JsonCache


def test_set_and_get_roundtrip(tmp_path):
    cache = JsonCache(cache_dir=tmp_path, ttl_seconds=3600)
    payload = {"ticker": "AAPL", "value": 42}
    cache.set("AAPL", payload)
    assert cache.get("AAPL") == payload


def test_get_missing_key(tmp_path):
    cache = JsonCache(cache_dir=tmp_path, ttl_seconds=3600)
    assert cache.get("UNBEKANNT") is None


def test_expired_entry_returns_none(tmp_path):
    cache = JsonCache(cache_dir=tmp_path, ttl_seconds=0)
    cache.set("AAPL", {"x": 1})
    assert cache.get("AAPL") is None


def test_corrupt_file_returns_none(tmp_path):
    cache = JsonCache(cache_dir=tmp_path, ttl_seconds=3600)
    cache.set("AAPL", {"x": 1})
    (tmp_path / "AAPL.json").write_text("kein json {", encoding="utf-8")
    assert cache.get("AAPL") is None


def test_key_with_special_characters(tmp_path):
    cache = JsonCache(cache_dir=tmp_path, ttl_seconds=3600)
    cache.set("BRK.B", {"x": 1})
    cache.set("^GDAXI", {"x": 2})
    assert cache.get("BRK.B") == {"x": 1}
    assert cache.get("^GDAXI") == {"x": 2}


def test_clear_single_and_all(tmp_path):
    cache = JsonCache(cache_dir=tmp_path, ttl_seconds=3600)
    cache.set("AAPL", {"x": 1})
    cache.set("MSFT", {"x": 2})
    cache.clear("AAPL")
    assert cache.get("AAPL") is None
    assert cache.get("MSFT") == {"x": 2}
    cache.clear()
    assert cache.get("MSFT") is None
