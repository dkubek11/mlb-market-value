import datetime
from collections import defaultdict

import pybaseball as pb
import requests

MLB_SEASONS_API = "https://statsapi.mlb.com/api/v1/seasons"
_CHUNK_DAYS = 14


def _season_date_range(season: int) -> tuple[str, str]:
    resp = requests.get(MLB_SEASONS_API, params={"sportId": 1, "season": season}, timeout=15)
    resp.raise_for_status()
    info = resp.json()["seasons"][0]
    start = info["regularSeasonStartDate"]
    end = min(info["regularSeasonEndDate"], _today())
    return start, end


def _today() -> str:
    return datetime.date.today().isoformat()


def _iter_date_chunks(start_str: str, end_str: str, chunk_days: int = _CHUNK_DAYS):
    """Yield inclusive (chunk_start, chunk_end) ISO date strings."""
    cur = datetime.date.fromisoformat(start_str)
    end = datetime.date.fromisoformat(end_str)
    while cur <= end:
        chunk_end = min(cur + datetime.timedelta(days=chunk_days - 1), end)
        yield cur.isoformat(), chunk_end.isoformat()
        cur = chunk_end + datetime.timedelta(days=1)


def fetch_extension(season: int) -> dict[int, float]:
    """Average release extension per pitcher, in feet.

    Not available on any per-season leaderboard (Statcast/FanGraphs only expose
    it per-pitch), so this chunks the regular season into small date windows
    and accumulates (sum, count) per pitcher instead of holding a full-season
    pitch-by-pitch DataFrame in memory.
    """
    start, end = _season_date_range(season)
    if start > end:
        return {}

    pb.cache.enable()

    totals: dict[int, float] = defaultdict(float)
    counts: dict[int, int] = defaultdict(int)

    for chunk_start, chunk_end in _iter_date_chunks(start, end):
        df = pb.statcast(start_dt=chunk_start, end_dt=chunk_end, verbose=False)
        if df is None or df.empty:
            continue
        sub = df[["pitcher", "release_extension"]].dropna()
        del df
        if sub.empty:
            continue
        grouped = sub.groupby("pitcher")["release_extension"].agg(["sum", "count"])
        for pid, row in grouped.iterrows():
            pid_int = int(pid)
            totals[pid_int] += float(row["sum"])
            counts[pid_int] += int(row["count"])

    return {
        pid: round(totals[pid] / counts[pid], 2)
        for pid in totals
        if counts[pid] > 0
    }
