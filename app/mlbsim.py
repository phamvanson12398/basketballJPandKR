"""🎲 Mô phỏng mùa giải: từ số trận thắng dự kiến (WAR) → chạy 10.000 mùa ngẫu nhiên.

Mỗi mùa: sức mạnh thật của đội dao động quanh mức dự kiến (chấn thương, phong độ: độ lệch ~4 trận),
rồi 162 trận, mỗi trận thắng với xác suất = sức mạnh / 162. Ra: trung bình, khoảng thường gặp, biểu đồ phân bố,
xác suất vượt 1 mốc (kỷ lục 116 trận của Cubs 1906 / Mariners 2001, mốc vào playoff…).
"""
from __future__ import annotations

import numpy as np

RECORD = 116                 # kỷ lục thắng 1 mùa MLB (Cubs 1906 – 152 trận, Mariners 2001 – 162 trận)
TALENT_SD = 4.0


def simulate(exp_wins: float, n: int = 10000, games: int = 162, seed: int | None = 7, sd: float = TALENT_SD,
             marks: dict | None = None) -> dict:
    rng = np.random.default_rng(seed)
    talent = rng.normal(exp_wins, sd, n).clip(games * 0.15, games * 0.88)
    wins = rng.binomial(games, talent / games)
    marks = marks if marks is not None else {"record": RECORD}
    lo, hi = int(wins.min()), int(wins.max())
    hist = {int(w): int(c) for w, c in zip(*np.unique(wins, return_counts=True))}
    return {
        "n": n, "games": games, "expected": round(float(exp_wins), 1),
        "mean": round(float(wins.mean()), 1), "median": int(np.median(wins)),
        "p10": int(np.percentile(wins, 10)), "p90": int(np.percentile(wins, 90)), "min": lo, "max": hi,
        "hist": hist,
        "prob": {k: round(float((wins >= v).mean()), 4) for k, v in marks.items()},
        "marks": dict(marks),
    }


def pct(x: float) -> str:
    """0.8912 → "89%" (dưới 1% → "1%未満")."""
    return "1%未満" if 0 < x < 0.01 else f"{round(x * 100)}%"
