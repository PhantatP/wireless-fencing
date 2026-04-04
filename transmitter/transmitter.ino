#include <esp_now.h>
#include <WiFi.h>

#define TIP_PIN 20
#define LAME_PIN 21

typedef struct struct_message {
  bool hit;
  unsigned long timestamp;
} struct_message;

struct_message hitData;

uint8_t receiverAddress[] = {0x24, 0x6F, 0x28, 0xAB, 0xCD, 0xEF}; // Replace with your receiver MAC

void setup() {
  Serial.begin(115200);
  WiFi.mode(WIFI_STA);

  // Init ESP-NOW
  if (esp_now_init() != ESP_OK) {
    Serial.println("ESP-NOW init failed");
    return;
  }

  esp_now_peer_info_t peerInfo = {};
  memcpy(peerInfo.peer_addr, receiverAddress, 6);
  peerInfo.channel = 0;
  peerInfo.encrypt = false;

  if (esp_now_add_peer(&peerInfo) != ESP_OK) {
    Serial.println("Failed to add peer");
    return;
  }

  pinMode(TIP_PIN, INPUT_PULLUP);
  pinMode(LAME_PIN, INPUT_PULLUP);
}

void loop() {
  if (digitalRead(TIP_PIN) == LOW && digitalRead(LAME_PIN) == LOW) {
    hitData.hit = true;
    hitData.timestamp = millis();
    esp_now_send(receiverAddress, (uint8_t *)&hitData, sizeof(hitData));
    Serial.println("Hit Sent!");
    delay(300); // debounce
  }
}
