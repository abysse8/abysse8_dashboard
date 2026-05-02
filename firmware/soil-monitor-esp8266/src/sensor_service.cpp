#include <Arduino.h>
#include <ESP8266WiFi.h>
#include <SPI.h>
#include "config.h"
#include "sensor_service.h"
#include "web_routes.h"

static uint16_t lastRaw[SENSOR_COUNT];
static uint8_t lastMoisture[SENSOR_COUNT];

static uint16_t readMCP3008(uint8_t channel)
{
    if (channel > 7) return 0;

    // MCP3008 needs a specific SPI speed (max ~2MHz at 3.3V)
    SPI.beginTransaction(SPISettings(1000000, MSBFIRST, SPI_MODE0));
    digitalWrite(MCP3008_CS, LOW);

    // Start bit + Single-ended bit + Channel bits
    SPI.transfer(0x01);
    uint8_t b2 = SPI.transfer((0x08 | channel) << 4);
    uint8_t b3 = SPI.transfer(0x00);

    digitalWrite(MCP3008_CS, HIGH);
    SPI.endTransaction();

    // Reconstruct 10-bit MCP3008 value.
    // With the command bytes used above, the last two bits of b2 are ADC bits 9 and 8,
    // and b3 contains ADC bits 7 through 0.
    uint16_t result = ((b2 & 0x03) << 8) | b3;

    if (channel == 0) {
        static unsigned long lastDebug = 0;
        if (millis() - lastDebug > 2000) {
            Serial.printf("MCP3008 DEBUG ch=%u b2=0x%02X b3=0x%02X result=%u CS=%u\n",
                          channel, b2, b3, result, MCP3008_CS);
            lastDebug = millis();
        }
    }

    if (result == 1023 && channel == 0) {
        static unsigned long lastErr = 0;
        if (millis() - lastErr > 5000) {
            Serial.println("DEBUG: Channel 0 is reading 1023. Check MCP3008 DOUT->MISO, CS pin, VREF, and shared GND.");
            lastErr = millis();
        }
    }

    return result;
}

static uint8_t rawToMoisture(uint16_t raw)
{
    // Calibration for typical capacitive soil moisture sensors
    // DRY_RAW: 850 (Air), WET_RAW: 350 (Water)
    // If you see 0 raw, it means the sensor is reading maximum conductance
    // or there is a wiring issue.
    const int DRY_RAW = 850;
    const int WET_RAW = 350;

    // Use a wider range or inverted logic if your sensor output is different
    // Capacitive sensors usually output higher voltage when dry.
    int moisture = map(raw, DRY_RAW, WET_RAW, 0, 100);
    moisture = constrain(moisture, 0, 100);

    return (uint8_t)moisture;
}

void setupSensors()
{
    pinMode(MCP3008_CS, OUTPUT);
    digitalWrite(MCP3008_CS, HIGH);
    SPI.begin();
}

void updateReadings()
{
    for (uint8_t ch = 0; ch < SENSOR_COUNT; ch++) {
        lastRaw[ch] = readMCP3008(ch);
        lastMoisture[ch] = rawToMoisture(lastRaw[ch]);
        
        // Periodic debug log to Serial
        static unsigned long lastDiag = 0;
        if (ch == 0 && millis() - lastDiag > 10000) {
            Serial.printf("Sensor Diagnostic: Ch0 Raw=%d (%d%%)\n", lastRaw[ch], lastMoisture[ch]);
            lastDiag = millis();
        }
    }
}

uint16_t getRaw(uint8_t channel)
{
    if (channel >= SENSOR_COUNT) return 0;
    return lastRaw[channel];
}

uint8_t getMoisture(uint8_t channel)
{
    if (channel >= SENSOR_COUNT) return 0;
    return lastMoisture[channel];
}

String buildReadingJson(uint8_t channel)
{
    String bedId = "bed" + String(channel + 1);
    String payload = "{";
    payload += "\"device_id\":\"" + String(DEVICE_ID) + "\",";
    payload += "\"message_type\":\"soil_reading\",";
    payload += "\"bed_id\":\"" + bedId + "\",";
    payload += "\"channel\":" + String(channel) + ",";
    payload += "\"moisture_raw\":" + String(getRaw(channel)) + ",";
    payload += "\"moisture_percent\":" + String(getMoisture(channel)) + ",";
    payload += "\"uptime_ms\":" + String(millis());
    payload += "}";
    return payload;
}

String buildHeartbeatJson()
{
    String payload = "{";
    payload += "\"device_id\":\"" + String(DEVICE_ID) + "\",";
    payload += "\"message_type\":\"heartbeat\",";
    payload += "\"uptime_ms\":" + String(millis()) + ",";
    payload += "\"rssi\":" + String(WiFi.RSSI());
    payload += "}";

    return payload;
}