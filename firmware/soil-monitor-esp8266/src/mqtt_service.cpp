#include <Arduino.h>
#include <ESP8266WiFi.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>

#include "secrets.h"
#include "config.h"
#include "sensor_service.h"
#include "mqtt_service.h"
#include "web_routes.h"

static WiFiClient wifiClient;
static PubSubClient mqttClient(wifiClient);

static void onMqttMessage(char* topic, byte* payload, unsigned int length)
{
    JsonDocument doc;
    if (deserializeJson(doc, payload, length)) return;

    const char* command = doc["command"];
    if (!command) return;

    if (strcmp(command, "start_livemonitor") == 0) {
        unsigned long durationSec = doc["duration_sec"] | doc["duration"] | 120;
        setLiveMonitor(true, durationSec * 1000UL);
        Serial.printf("Live monitor on: %lus\n", durationSec);
    } else if (strcmp(command, "stop_livemonitor") == 0) {
        setLiveMonitor(false);
        Serial.println("Live monitor off");
    }
}

static bool connectMQTT()
{
    String clientId = String(DEVICE_ID) + "-" + String(ESP.getChipId(), HEX);

    Serial.print("Connecting to MQTT broker ");
    Serial.print(MQTT_HOST);
    Serial.print(" on port ");
    Serial.println(MQTT_PORT);

    if (mqttClient.connect(clientId.c_str(), MQTT_USER, MQTT_PASS)) {
        Serial.println("MQTT connected.");

        String statusTopic = String(MQTT_BASE_TOPIC) + "/status";
        mqttClient.publish(statusTopic.c_str(), "online", true);

        String cmdTopic = String(MQTT_BASE_TOPIC) + "/commands";
        mqttClient.subscribe(cmdTopic.c_str());

        return true;
    }

    int state = mqttClient.state();
    Serial.print("MQTT failed rc=");
    Serial.println(state);
    
    if (state == -2) {
        Serial.println("Hint: Broker unreachable. Check MQTT_HOST IP in secrets.h");
    } else if (state == -4) {
        Serial.println("Hint: Bad credentials. Check MQTT_USER/PASS in secrets.h");
    }
    
    return false;
}

void setupMQTT()
{
    mqttClient.setServer(MQTT_HOST, MQTT_PORT);
    mqttClient.setCallback(onMqttMessage);
    mqttClient.setBufferSize(512);
    connectMQTT();
}

void handleMQTT()
{
    if (!mqttClient.connected()) {
        connectMQTT();
    }

    mqttClient.loop();
}

void publishReading()
{
    if (!mqttClient.connected()) {
        connectMQTT();
    }

    if (!mqttClient.connected()) return;

    for (uint8_t ch = 0; ch < SENSOR_COUNT; ch++) {
        String bedId = "bed" + String(ch + 1);
        String topic = "growroom/soil/" + bedId + "/reading";
        String payload = buildReadingJson(ch);
        
        Serial.print("Publishing reading (ch ");
        Serial.print(ch);
        Serial.print(", ");
        Serial.print(payload.length());
        Serial.print(" bytes) to ");
        Serial.println(topic);

        if (!mqttClient.publish(topic.c_str(), payload.c_str())) {
            Serial.print("Publish FAILED for ch ");
            Serial.println(ch);
        }
        
        // Small delay to avoid flooding and give the broker time
        delay(10);
    }
}

void publishHeartbeat()
{
    if (!mqttClient.connected()) return;

    // Use contract: devices/{device_id}/heartbeat
    String topic = String(MQTT_BASE_TOP