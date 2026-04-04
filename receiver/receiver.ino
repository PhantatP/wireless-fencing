#include <esp_now.h>
#include <WiFi.h>

typedef struct struct_message {
  bool hit;
  unsigned long timestamp;
} struct_message;

struct_message incomingData;

void OnDataRecv(const uint8_t * mac, const uint8_t *incomingDataRaw, int len) {
  memcpy(&incomingData, incomingDataRaw, sizeof(incomingData));
  if (incomingData.hit) {
    Serial.print("Hit Received at: ");
    Serial.println(incomingData.timestamp);
    // Add code here to light up LED or update score
  }
}

void setup() {
  Serial.begin(115200);
  WiFi.mode(WIFI_STA);
  if (esp_now_init() != ESP_OK) {
    Serial.println("ESP-NOW init failed");
    return;
  }
  esp_now_register_recv_cb(OnDataRecv);
}

void loop() {
  // Nothing here — waits for hits to come in
}
