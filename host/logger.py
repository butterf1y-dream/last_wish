#!/usr/bin/env python3
"""wifi_mapper 시리얼 로거

C6가 UART로 흘리는 AP/SCAN/SWEEP 라인을 받아서,
지점 명령이 들어오면 그 사이 샘플을 AP별로 평균해 points.csv에 기록한다.

명령 (로거 실행 중 타이핑):
  p <x>,<y>   현재 위치 지점 기록   예: p 3.5,2.0
  q           종료 (aps.csv 저장)
"""
import argparse
import csv
import os
import select
import sys
import time
from collections import defaultdict

try:
    import serial
except ImportError:
    sys.exit("pyserial 필요: .venv/bin/pip install -r host/requirements.txt")


def main():
    ap = argparse.ArgumentParser(description="wifi_mapper 시리얼 로거")
    ap.add_argument("--port", default="/dev/ttyACM0")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--out", default="points.csv")
    ap.add_argument("--aps", default="aps.csv")
    ap.add_argument("--raw", default="raw.log")
    args = ap.parse_args()

    ser = serial.Serial(args.port, args.baud, timeout=0.1)
    print(f"포트 {args.port} 열림 (Ctrl-C로 종료)")
    print("명령: p <x>,<y> = 지점 기록 | q = 종료")

    ap_map = {}               # ap_id -> 메타정보
    buf = defaultdict(list)   # ap_id -> [rssi...] (지점 사이 샘플)

    fields = ["point", "x", "y", "ap_id", "bssid", "ssid", "channel",
              "rssi_avg", "samples"]
    out_exists = os.path.exists(args.out) and os.path.getsize(args.out) > 0

    with open(args.out, "a", newline="") as fout, \
         open(args.raw, "a", buffering=1) as fraw:
        w = csv.DictWriter(fout, fieldnames=fields)
        if not out_exists:
            w.writeheader()

        n_point = 0
        try:
            while True:
                r, _, _ = select.select([ser, sys.stdin], [], [], 0.2)
                for fd in r:
                    if fd is ser:
                        line = ser.readline().decode("utf-8", "replace").strip()
                        if not line:
                            continue
                        fraw.write(f"{time.time():.3f} {line}\n")
                        if line.startswith("AP,"):
                            p = line.split(",")
                            if len(p) >= 6:
                                try:
                                    ap_id = int(p[1])
                                    ch = int(p[4])
                                    rssi = int(p[5])
                                except ValueError:
                                    continue
                                meta = ap_map.setdefault(ap_id, {
                                    "bssid": p[2], "ssid": p[3],
                                    "channel": ch, "first": time.time(),
                                })
                                meta["channel"] = ch
                                meta["last"] = time.time()
                                meta["last_rssi"] = rssi
                                buf[ap_id].append(rssi)
                                print(f"[AP {ap_id:>3}] {meta['ssid']:<20} "
                                      f"{p[2]} ch{ch} {rssi:>4} dBm")
                        elif line.startswith(("SCAN,", "SWEEP,", "BOOT,")):
                            print(line)
                    elif fd is sys.stdin:
                        cmd = sys.stdin.readline().strip()
                        if not cmd:
                            continue
                        if cmd in ("q", "quit", "exit"):
                            return
                        if cmd.startswith("p"):
                            parts = cmd[1:].replace(",", " ").split()
                            if len(parts) < 2:
                                print("형식: p <x>,<y>  예: p 3.5,2.0")
                                continue
                            try:
                                x, y = float(parts[0]), float(parts[1])
                            except ValueError:
                                print("숫자로 입력해: p 3.5,2.0")
                                continue
                            written = 0
                            for ap_id, samples in buf.items():
                                meta = ap_map[ap_id]
                                w.writerow({
                                    "point": n_point, "x": x, "y": y,
                                    "ap_id": ap_id,
                                    "bssid": meta["bssid"],
                                    "ssid": meta["ssid"],
                                    "channel": meta["channel"],
                                    "rssi_avg": round(
                                        sum(samples) / len(samples), 1),
                                    "samples": len(samples),
                                })
                                written += 1
                            buf.clear()
                            n_point += 1
                            print(f"지점 #{n_point} 기록: ({x}, {y}) "
                                  f"— AP {written}개 평균 저장")
                        else:
                            print("명령: p <x>,<y> | q")
        except KeyboardInterrupt:
            print("\n종료")
        finally:
            with open(args.aps, "w", newline="") as faps:
                wa = csv.writer(faps)
                wa.writerow(["ap_id", "bssid", "ssid", "channel",
                             "first_seen", "last_seen", "last_rssi"])
                for ap_id, meta in sorted(ap_map.items()):
                    wa.writerow([ap_id, meta["bssid"], meta["ssid"],
                                 meta["channel"],
                                 f"{meta['first']:.1f}",
                                 f"{meta['last']:.1f}",
                                 meta["last_rssi"]])
            print(f"aps.csv 저장됨: AP {len(ap_map)}개")


if __name__ == "__main__":
    main()
