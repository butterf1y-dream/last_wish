/*
 * wifi_mapper - passive beacon scanner (ESP32-C6, ESP-IDF v6.0)
 *
 * 듣기 전용 스캐너:
 *   채널 1~13을 돌면서 비컨만 수동(passive) 스캔하고,
 *   AP마다 고유번호(처음 잡힌 순서)를 붙여 UART로 출력한다.
 *
 * 출력 형식:
 *   BOOT,wifi_mapper,ch=1-13,passive_ms=120
 *   SCAN,<channel>
 *   AP,<id>,<BSSID>,<SSID>,<channel>,<rssi>
 *   SWEEP,<sweep_index>,<지금까지 발견한 AP 수>
 *
 * id는 BSSID 기준. 같은 SSID를 쓰는 증폭기라도 기기마다 다른 번호가 붙는다.
 *
 * 네트워크 접속/패킷 송신 없음.
 */

#include <stdio.h>
#include <string.h>

#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_wifi.h"
#include "esp_event.h"
#include "esp_netif.h"
#include "nvs_flash.h"

#define MAX_APS     64
#define CH_START    1
#define CH_END      13
#define PASSIVE_MS  120

/* 같은 SSID를 쓰는 증폭기들만 골라서 기록하려면 1로.
 * (예: 학교의 2.4G SSID) 0이면 모든 AP를 기록. */
#define SSID_FILTER_ENABLE 0
#define SSID_FILTER        "MY_SCHOOL_2G"

typedef struct {
    uint8_t bssid[6];
    int     id;
    char    ssid[33];
} seen_ap_t;

/* 전역/정적 버퍼 (스택 넘침 방지) */
static seen_ap_t        s_seen[MAX_APS];
static int              s_seen_count;
static int              s_next_id = 1;
static wifi_ap_record_t s_records[MAX_APS];

static int find_or_add(const uint8_t *bssid)
{
    for (int i = 0; i < s_seen_count; i++) {
        if (memcmp(s_seen[i].bssid, bssid, 6) == 0) {
            return s_seen[i].id;
        }
    }
    if (s_seen_count >= MAX_APS) {
        return -1;
    }
    memcpy(s_seen[s_seen_count].bssid, bssid, 6);
    s_seen[s_seen_count].id = s_next_id++;
    s_seen[s_seen_count].ssid[0] = '\0';
    return s_seen[s_seen_count++].id;
}

/* CSV 파싱이 깨지지 않도록 SSID를 안전하게 치환 */
static void sanitize(char *dst, const char *src, size_t maxlen)
{
    size_t i = 0;
    for (; i < maxlen - 1 && src[i] != '\0'; i++) {
        unsigned char c = (unsigned char)src[i];
        dst[i] = (c >= 0x20 && c < 0x7f && c != ',') ? (char)c : '_';
    }
    dst[i] = '\0';
}

static void scan_channel(uint8_t ch)
{
    wifi_scan_config_t cfg = {
        .channel = ch,
        .show_hidden = false,
        .scan_type = WIFI_SCAN_TYPE_PASSIVE,
        .scan_time.passive = PASSIVE_MS,
    };

    printf("SCAN,%u\n", (unsigned)ch);
    if (esp_wifi_scan_start(&cfg, true) != ESP_OK) {
        return;
    }

    uint16_t num = MAX_APS;
    if (esp_wifi_scan_get_ap_num(&num) != ESP_OK) {
        return;
    }
    if (esp_wifi_scan_get_ap_records(&num, s_records) != ESP_OK) {
        return;
    }

    for (int i = 0; i < num; i++) {
        wifi_ap_record_t *r = &s_records[i];
        int id = find_or_add(r->bssid);
        if (id < 0) {
            continue;
        }
        char ssid[33];
        sanitize(ssid, (const char *)r->ssid, sizeof(ssid));
        if (ssid[0] == '\0') {
            strcpy(ssid, "hidden");
        }
        if (SSID_FILTER_ENABLE && strcmp(ssid, SSID_FILTER) != 0) {
            continue;
        }
        printf("AP,%d,%02X:%02X:%02X:%02X:%02X:%02X,%s,%u,%d\n",
               id,
               r->bssid[0], r->bssid[1], r->bssid[2],
               r->bssid[3], r->bssid[4], r->bssid[5],
               ssid,
               (unsigned)r->primary,
               (int)r->rssi);
    }
}

void app_main(void)
{
    setvbuf(stdout, NULL, _IONBF, 0);

    ESP_ERROR_CHECK(nvs_flash_init());
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    esp_netif_create_default_wifi_sta();

    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_start());

    /* KR 기준으로 1~13채널 전체 스캔 허용 */
    wifi_country_t country = {
        .cc = "KR",
        .schan = 1,
        .nchan = 13,
        .max_tx_power = 20,
        .policy = WIFI_COUNTRY_POLICY_MANUAL,
    };
    esp_wifi_set_country(&country);

    printf("BOOT,wifi_mapper,ch=%u-%u,passive_ms=%u\n",
           (unsigned)CH_START, (unsigned)CH_END, (unsigned)PASSIVE_MS);

    unsigned sweep = 0;
    while (1) {
        for (uint8_t ch = CH_START; ch <= CH_END; ch++) {
            scan_channel(ch);
        }
        printf("SWEEP,%u,%d\n", sweep++, s_seen_count);
        vTaskDelay(pdMS_TO_TICKS(50));
    }
}
