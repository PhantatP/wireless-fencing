// ═══════════════════════════════════════════════════════════════════
//  Sabre Fencing — Receiver / Scoring Box Firmware
//  Board : ESP32 DevKit V1
// ═══════════════════════════════════════════════════════════════════

#include <esp_now.h>
#include <WiFi.h>
#include <esp_wifi.h>
#include "scoring.h"

// ── Config ─────────────────────────────────────────────────────────
#define DISCONNECT_MS     2500   // ms without heartbeat = transmitter disconnected

// ── Packet structure (must match transmitter exactly) ───────────────
typedef enum : uint8_t {
  PKT_TOUCH     = 0x01,
  PKT_HEARTBEAT = 0x02,
} PacketType;

typedef struct {
  uint8_t  type;
  uint8_t  fencer_id;      // whose lame was touched: 0 = Left, 1 = Right
  uint32_t timestamp_ms;
} TouchPacket;

// ── Connection state ────────────────────────────────────────────────
static volatile uint32_t lastHeartbeat[2] = {0, 0};
static bool     isConnected[2]   = {false, false};

// ── Touch event flags (written by ESP-NOW callback, read by loop) ───
static volatile bool     touchArrived[2]     = {false, false};
static volatile uint32_t touchArrivalTime[2] = {0, 0};

// ── Scoring rules (170 ms window, see scoring.h) ────────────────────
static Scorer scorer;

// ── ESP-NOW callback ────────────────────────────────────────────────
// Runs in WiFi task context — keep short, no Serial here
// Callback signature of ESP32 Arduino core 3.x
void onDataRecv(const esp_now_recv_info_t *info, const uint8_t *data, int len) {
  if (len != sizeof(TouchPacket)) return;

  TouchPacket pkt;
  memcpy(&pkt, data, sizeof(pkt));

  if (pkt.fencer_id > 1) return;

  if (pkt.type == PKT_TOUCH) {
    // Use receiver's own millis() — transmitter clocks are not synchronized
    touchArrivalTime[pkt.fencer_id] = millis();
    touchArrived[pkt.fencer_id]     = true;   // set last: loop reads it first
  } else if (pkt.type == PKT_HEARTBEAT) {
    lastHeartbeat[pkt.fencer_id] = millis();
  }
}

// ── Serial output ───────────────────────────────────────────────────
// HIT:L = the LEFT fencer made a hit, so the left light goes on.
// A double hit sends HIT:L or HIT:R first, then HIT:BOTH.
void reportHit(Result result) {
  if (result == LEFT_HIT)  Serial.println("HIT:L");
  if (result == RIGHT_HIT) Serial.println("HIT:R");
  if (result == BOTH_HIT)  Serial.println("HIT:BOTH");
}

void reportConn(int fencer, bool connected) {
  if (fencer == 0) Serial.println(connected ? "CONN:L:1" : "CONN:L:0");
  else             Serial.println(connected ? "CONN:R:1" : "CONN:R:0");
}

// ── Setup ───────────────────────────────────────────────────────────
void setup() {
  Serial.begin(115200);

  WiFi.mode(WIFI_STA);
  esp_wifi_set_ps(WIFI_PS_NONE);

  if (esp_now_init() != ESP_OK) {
    Serial.println("ESP-NOW init failed");
    return;
  }

  // Fixed channel — must match transmitter
  esp_wifi_set_channel(1, WIFI_SECOND_CHAN_NONE);
  esp_now_register_recv_cb(onDataRecv);

  Serial.println("Receiver ready");
}

// ── Loop ────────────────────────────────────────────────────────────
void loop() {
  // ── 1. Connection watchdog ───────────────────────────────────────
  for (int i = 0; i < 2; i++) {
    uint32_t last = lastHeartbeat[i];
    if (last == 0) continue;               // never heard from this fencer yet
    bool alive = (millis() - last) < DISCONNECT_MS;   // time read after last, never negative
    if (alive != isConnected[i]) {
      isConnected[i] = alive;
      reportConn(i, alive);
    }
  }

  // ── 2. Read touch flags, clearing them straight away ─────────────
  bool     lameL = touchArrived[0];  uint32_t tsL = touchArrivalTime[0];
  bool     lameR = touchArrived[1];  uint32_t tsR = touchArrivalTime[1];
  if (lameL) touchArrived[0] = false;
  if (lameR) touchArrived[1] = false;

  // ── 3. Score. A touch on the RIGHT lame is a hit made by LEFT ─────
  reportHit(scorer.update(millis(), lameR, tsR, lameL, tsL));
}
