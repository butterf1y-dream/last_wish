#!/usr/bin/env python3
"""CSI 베이스라인. still/walk CSV로 임계값을 정하고 판정.

사용:
  .venv/bin/python host/csi_baseline.py data/csi/still_*.csv data/csi/walk_*.csv

출력: 임계값 1개 + 각 파일 판정 결과. ML 전 단계.
"""
import csv
import glob
import sys

import numpy as np


def load_frames(path):
    """각 프레임의 서브캐리어 진폭 배열 리스트 + 타임스탬프 반환."""
    amps = []
    with open(path) as f:
        for row in csv.DictReader(f):
            d = row.get("data", "").strip().strip('"').strip("[]")
            if not d:
                continue
            vals = np.fromstring(d, dtype=int, sep=",")
            m = (vals.size // 2) * 2
            if m < 4:
                continue
            v = vals[:m].reshape(-1, 2).astype(float)
            amps.append(np.sqrt(v[:, 0] ** 2 + v[:, 1] ** 2))
    return amps


def motion(amps):
    """프레임간 진폭 변화 평균."""
    a = np.asarray(amps)
    return np.mean(np.abs(np.diff(a, axis=0)), axis=1)


def main():
    if len(sys.argv) < 3:
        sys.exit("사용: csi_baseline.py <still.csv> <walk.csv> [...]")
    files = []
    for pat in sys.argv[1:]:
        files.extend(glob.glob(pat))
    if not files:
        sys.exit("파일 없음")

    # 첫 파일 = still, 나머지 = walk 취급
    still = motion(load_frames(files[0]))
    walk_parts = [motion(load_frames(p)) for p in files[1:]]
    walk = np.concatenate(walk_parts) if walk_parts else np.array([])

    thr = (np.percentile(still, 95) + np.percentile(walk, 5)) / 2
    print(f"still: {len(still)}프레임 중앙값 {np.median(still):.2f}")
    print(f"walk:  {len(walk)}프레임 중앙값 {np.median(walk):.2f}")
    print(f"임계값: {thr:.2f}")
    for p in files:
        m = motion(load_frames(p))
        rate = (m > thr).mean() * 100
        print(f"  {p}: motion 비율 {rate:.1f}% → {'WALK' if rate > 50 else 'STILL'}")


if __name__ == "__main__":
    main()
