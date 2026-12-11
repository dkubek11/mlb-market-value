"""Unit tests for chunked Statcast release extension fetching."""

import pandas as pd

from app.pipeline import statcast_extension


def test_iter_date_chunks_splits_range_cleanly() -> None:
    chunks = list(statcast_extension._iter_date_chunks("2026-04-01", "2026-05-03", chunk_days=14))
    assert chunks == [
        ("2026-04-01", "2026-04-14"),
        ("2026-04-15", "2026-04-28"),
        ("2026-04-29", "2026-05-03"),
    ]


def test_fetch_extension_computes_weighted_mean_across_chunks(monkeypatch) -> None:
    monkeypatch.setattr(statcast_extension, "_season_date_range", lambda _season: ("2026-04-01", "2026-04-20"))

    chunk_frames = {
        ("2026-04-01", "2026-04-14"): pd.DataFrame(
            {
                "pitcher": [101, 101, 102, None],
                "release_extension": [6.0, 6.2, float("nan"), 7.0],
                "extra_unused_col": ["a", "b", "c", "d"],
            }
        ),
        ("2026-04-15", "2026-04-20"): pd.DataFrame(
            {
                "pitcher": [101, 102],
                "release_extension": [6.5, 5.8],
                "extra_unused_col": ["e", "f"],
            }
        ),
    }

    calls: list[tuple[str, str]] = []

    def fake_statcast(start_dt: str, end_dt: str, verbose: bool = False):
        calls.append((start_dt, end_dt))
        return chunk_frames[(start_dt, end_dt)]

    monkeypatch.setattr(statcast_extension.pb, "statcast", fake_statcast)
    cache_calls: list[bool] = []
    monkeypatch.setattr(statcast_extension.pb.cache, "enable", lambda: cache_calls.append(True))

    result = statcast_extension.fetch_extension(2026)
    assert cache_calls == [True]
    assert calls == [("2026-04-01", "2026-04-14"), ("2026-04-15", "2026-04-20")]
    # Pitcher 101: (6.0 + 6.2 + 6.5) / 3 = 6.2333... -> 6.23
    assert result[101] == 6.23
    # Pitcher 102: only 5.8 (NaN in first chunk ignored)
    assert result[102] == 5.8


def test_fetch_extension_returns_empty_before_season_starts(monkeypatch) -> None:
    monkeypatch.setattr(statcast_extension, "_season_date_range", lambda _season: ("2026-04-01", "2026-03-01"))
    assert statcast_extension.fetch_extension(2026) == {}
