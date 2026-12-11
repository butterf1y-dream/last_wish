# wifi_mapper — 반마다 있는 AP 신호로 건물 구조 추정

ESP32-C6 두 대 중 한 대를 **수동(passive) 스캐너**로 만들어서,
주변 AP(증폭기)의 **비컨만 듣고** `고유번호, BSSID, SSID, 채널, RSSI`를
USB 시리얼로 흘려보내고, PC에서 지점별로 평균을 내서 히트맵을 그리는 프로젝트.

- 네트워크에 **접속하지 않고 듣기만 함** (deauth/접속/전송 없음)
- AP마다 고유번호(ID)는 "처음 잡힌 순서"로 1, 2, 3... 자동 부여
- 교실마다 AP가 있으니 AP 위치는 이미 아는 상태 → 신호가 급격히 약해지는
  경계가 벽/복도 구조를 보여줌
- 측정 데이터(`data/`, `out/`)는 **로컬 전용** — git에 포함되지 않고
  `./log.sh`, `./map.sh`를 실행할 때 자동 생성됨

## 구조

```
last_wish/
├── firmware/            # ESP-IDF v6.0.3 프로젝트 (ESP32-C6)
│   ├── CMakeLists.txt
│   ├── sdkconfig.defaults
│   └── main/
│       ├── CMakeLists.txt
│       └── main.c       # passive scan → UART 출력
├── host/
│   ├── logger.py        # 시리얼 → 지점 평균 → points.csv
│   ├── heatmap.py       # points.csv → AP별 히트맵 + "가장 센 AP" 지도
│   └── requirements.txt
└── README.md
```

## 준비물

- ESP32-C6 보드 1개 이상 (DevKitC-1 등), USB-C 케이블
- 노트북 (로거/플롯용)
- 건물 평면도 (있으면 검증용, 없어도 됨)

## 1. ESP-IDF 설치 (1회)

```bash
cd ~/esp/esp-idf
./install.sh esp32c6
source export.sh          # 터미널마다 필요
```

`idf.py`가 "cmake must be available on the PATH"라고 하면 (Arch에 cmake/ninja가
없는 경우) 둘 중 하나:

```bash
# A. 시스템 패키지로 (sudo 필요)
sudo pacman -S cmake ninja

# B. sudo 없이 IDF 파이썬 환경에 (이 PC에서 사용한 방법)
~/.espressif/python_env/idf6.0_py3.14_env/bin/pip install cmake ninja
```

## 2. 펌웨어 빌드/플래시

```bash
cd ~/Desktop/last_wish/firmware
idf.py set-target esp32c6
idf.py build
idf.py -p /dev/ttyACM0 flash
```

플래시 후 `idf.py monitor` 대신 아래 로거를 쓸 것 (CSV 파싱 때문).

## 3. 로거 실행 (PC)

```bash
cd ~/Desktop/last_wish
python3 -m venv --system-site-packages .venv
.venv/bin/pip install -r host/requirements.txt
.venv/bin/python host/logger.py --port /dev/ttyACM0 --out data/session1_points.csv
```

로거 명령:
- `p 3.5,2.0`  → 현재 위치 (x,y) 지점 기록. 이전 지점 이후 쌓인
  샘플들을 AP별로 평균해서 points.csv에 씀
- `q`         → 종료 (aps.csv 저장)

`aps.csv`에 `ID ↔ BSSID ↔ SSID` 매핑이 저장되니, 교실마다 가서
"이 방의 AP는 몇 번"인지 기록해두면 지도 해석이 쉬워짐.

## 4. 측정 방법

### 증폭기(AP) 고유번호

- 번호는 **SSID가 아니라 BSSID(MAC)** 기준으로 붙음 → 증폭기들이
  같은 SSID를 써도 각자 1, 2, 3... 번호를 받음
- 한 대의 증폭기가 2.4G/5G/IoT 등 여러 BSSID를 내보내면 같은 기기인데
  번호가 여러 개로 보일 수 있음. `aps.csv`에서 BSSID 앞 4옥텟
  (예: `AA:BB:CC:DD:xx:xx`) 앞 4옥텟이 같으면 같은 증폭기로 묶으면 됨
- C6는 **2.4GHz만** 들음 → 학교의 2.4G SSID가 잡힘
  (메인 SSID가 5GHz 전용이면 C6에는 안 보임).
  특정 SSID만 골라내려면 `firmware/main/main.c`의
  `SSID_FILTER_ENABLE`을 1로, `SSID_FILTER`를 실제 SSID로 바꾸고 재빌드

### 측정 절차

1. 건물 평면도에 원점(0,0)을 정하고 1~2m 격자를 그림
2. 각 격자점에서 3~5초 대기(채널 1~13 한 바퀴 ≈ 2초) 후 `p x,y` 입력
3. 복도 + 교실 안쪽을 골고루 걷기 (벽 양쪽 모두 찍어야 경계가 보임)

## 5. 지도 그리기

```bash
.venv/bin/python host/heatmap.py data/session1_points.csv -o out --step 0.5
```

결과물:
- `out/ap_<ID>.png`  → AP별 RSSI 히트맵
- `out/best_ap.png`  → 각 위치에서 가장 센 AP 번호 지도
- `out/summary.csv`  → AP별 평균/최대 RSSI

## 6. 해석 팁

- RSSI가 짧은 거리에서 뚝 떨어지는 라인 = 벽 (콘크리트 > 벽돌 > 석고보드)
- `best_ap.png`에서 영역이 나뉘는 경계 ≈ 방/복도 구분
- 2.4GHz는 투과가 잘 돼서 경계가 흐릿하니, 지점당 샘플을 늘리면 나아짐

## 주의

- **수동 스캔 전용.** 네트워크에 접속하거나 패킷을 보내지 않기
- 학교/공공장소에서 측정할 땐 담당 선생님 허락을 받는 게 좋음
- 수집한 SSID/BSSID 목록은 과제용으로만 사용

## 라이선스

MIT (LICENSE 참조)
