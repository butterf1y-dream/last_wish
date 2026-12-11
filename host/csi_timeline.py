#!/usr/bin/env python3
"""CSI 타임라인. CSV 1개를 초 단위로 잘라 motion을 보여줌.

사용:
  .venv/bin/python host/csi_timeline.py data/csi/hand_xxx.csv -o out/timeline.png
  .venv/bin/python host/csi_timeline.py data/csi/hand_xxx.csv --thr 5.8

출력: 초별 motion 중앙값 그래프 + 임계값 초과 초 목록.
"""
import argparse
import csv
import os

import numpy as np


def load(path):
    ts, amps = [], []
    with open(path) as f:
        for row in csv.DictReader(f):
            try:
                ts.append(int(row["local_timestamp"]))
                d = row.get("data", "").strip().strip('"').strip("[]")
                vals = np.fromstring(d, dtype=int, sep=",")
                m = (vals.size // 2) * 2
                if m < 4:
                    ts.pop()
                    continue
                v = vals[:m].reshape(-1, 2).astype(float)
                amps.append(np.sqrt(v[:, 0] ** 2 + v[:, 1] ** 2))
            except (ValueError, KeyError):
                continue
    return np.array(ts), amps


def main():
    ap = argparse.ArgumentParser(description="CSI 초별 타임라인")
    ap.add_argument("csv")
    ap.add_argument("-o", "--out", default="out/timeline.png")
    ap.add_argument("--thr", type=float, default=5.8)
    ap.add_argument("--win", type=int, default=1, help="집계 단위(초)")
    args = ap.parse_args()

    ts, amps = load(args.csv)
    if len(amps) < 10:
        raise SystemExit("프레임 부족")

    a = np.asarray(amps)
    md = np.mean(np.abs(np.diff(a, axis=0)), axis=1)
    t = ts[1:] - ts[0]  # 시작점 기준 us

    sec = (t // (1_000_000 * args.win)).astype(int)
    nsec = sec.max() + 1
    med, ratio = np.zeros(nsec), np.zeros(nsec)
    for s in range(nsec):
        m = md[sec == s]
        med[s] = np.median(m) if len(m) else 0
        ratio[s] = (m > args.thr).mean() if len(m) else 0

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(12, 4))
    ax.bar(range(nsec), ratio * 100, alpha=0.4, label="active %")
    ax.plot(range(nsec), med, "o-", lw=1.5, label="median motion")
    ax.axhline(args.thr, ls="--", label=f"thr {args.thr}")
    ax.set_xlabel(f"seconds (x{args.win})")
    ax.set_ylabel("motion")
    ax.set_title(f"{os.path.basename(args.csv)} — {nsec}s, {len(md)} frames")
    ax.legend()
    fig.tight_layout()
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    fig.savefig(args.out, dpi=120)

    active = [str(s) for s in range(nsec) if ratio[s] > 0.3]
    print(f"저장: {args.out} ({nsec}초)")
    print(f"전체 active: {(md > args.thr).mean()*100:.1f}%")
    print(f"움직임 센 초 ({len(active)}): {', '.join(active) if active else '없음'}")


if __name__ == "__main__":
    main()
