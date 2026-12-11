# csi

C6(송신) + ESP32(수신)로 서브캐리어 변화를 본다.

```bash
cd csi_send && idf.py -p /dev/ttyACM0 flash   # 송신기
cd ../csi_recv && idf.py -p /dev/ttyUSB0 flash # 수신기
```

`tools/csi_viewer.html`을 Chrome으로 열어 수신기 포트 선택하면 실시간 그래프.

원본: [espressif/esp-csi](https://github.com/espressif/esp-csi) (Apache-2.0).
IDF v6용 `WIFI_BW40/BW20` 패치 적용됨.
