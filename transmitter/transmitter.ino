// ═══════════════════════════════════════════════════════════════════
//  Sabre Fencing — Transmitter Firmware
//  Board : ESP32-C3 Super Mini
//  Flash once per fencer, change only FENCER_ID between the two boards
// ═══════════════════════════════════════════════════════════════════

#include <WiFi.h>
#include <esp_now.h>
#include <esp_wifi.h>

// ── Config ─────────────────────────────────────────────────────────
#define FENCER_ID 0       // 0 = Left fencer,  1 = Right fencer
#define LAME_PIN 2        // GPIO2 → body wire socket Pin A (lame)
#define DEBOUNCE_MS 5     // ms pin must be stable before registering
#define LOCKOUT_MS 500    // ms to ignore further touches after one fires
#define HEARTBEAT_MS 1000 // ms between alive pings to receiver

// ESP32 DevKit V1 MAC — confirmed from maccheck sketch
uint8_t receiverMAC[] = {0xB0, 0xA7, 0x32, 0x08, 0x3B, 0x98};

// ── Packet structure (shared with receiver) ─────────────────────────
typedef enum : uint8_t {
  PKT_TOUCH = 0x01,
  PKT_HEARTBEAT = 0x02,
} PacketType;

typedef struct {
  uint8_t type;
  uint8_t fencer_id;
  uint32_t
      timestamp_ms; // millis() at moment of touch — receiver compares these
} TouchPacket;

// ── State ───────────────────────────────────────────────────────────
static bool lastRaw = HIGH;
static bool stableState = HIGH;
static uint32_t debounceStart = 0;
static uint32_t lockoutStart = 0;
static uint32_t heartbeatLast = 0;

// ── Send helper ─────────────────────────────────────────────────────
void sendPacket(PacketType type) {
  TouchPacket pkt;
  pkt.type = type;
  pkt.fencer_id = FENCER_ID;
  pkt.timestamp_ms = millis();
  esp_now_send(receiverMAC, (uint8_t *)&pkt, sizeof(pkt));
}

// ── Setup ───────────────────────────────────────────────────────────
void setup() {
  Serial.begin(115200);

  pinMode(LAME_PIN, INPUT_PULLUP);
  // LAME_PIN reads HIGH normally.
  // Touch: opponent's blade (GND) contacts lame → LAME_PIN pulled LOW.

  WiFi.mode(WIFI_STA);
  esp_wifi_set_ps(
      WIFI_PS_NONE); // disable WiFi power save → lower, consistent latency

  if (esp_now_init() != ESP_OK) {
    Serial.println("ESP-NOW init failed");
    return;
  }

  esp_now_peer_info_t peer = {};
  memcpy(peer.peer_addr, receiverMAC, 6);
  peer.channel = 1; // fixed channel — receiver must use same channel
  peer.encrypt = false;

  if (esp_now_add_peer(&peer) != ESP_OK) {
    Serial.println("Peer add failed");
    return;
  }

  Serial.printf("Transmitter ready  |  Fencer: %s\n",
                FENCER_ID == 0 ? "LEFT" : "RIGHT");
}

// ── Loop ────────────────────────────────────────────────────────────
void loop() {
  uint32_t now = millis();
  bool raw = digitalRead(LAME_PIN);

  // ── Debounce ────────────────────────────────────────────────────
  if (raw != lastRaw) {
    debounceStart = now;
    lastRaw = raw;
  }

  if ((now - debounceStart) >= DEBOUNCE_MS && raw != stableState) {
    stableState = raw;

    // Falling edge = lame just touched
    if (stableState == LOW) {
      if ((now - lockoutStart) >= LOCKOUT_MS) {
        lockoutStart = now;
        sendPacket(PKT_TOUCH);
        Serial.printf("TOUCH sent  ts=%lu\n", now);
      }
    }
  }

  // ── Heartbeat ───────────────────────────────────────────────────
  if ((now - heartbeatLast) >= HEARTBEAT_MS) {
    heartbeatLast = now;
    sendPacket(PKT_HEARTBEAT);
  }
}
