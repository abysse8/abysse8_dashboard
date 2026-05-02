#include <Arduino.h>
#include <ESP8266WebServer.h>

#include "sensor_service.h"
#include "mqtt_service.h"
#include "web_routes.h"

ESP8266WebServer server(80);

static bool liveMode = false;
static unsigned long liveUntilMs = 0;

void setLiveMonitor(bool enabled, unsigned long durationMs)
{
    liveMode = enabled;
    liveUntilMs = enabled && durationMs > 0 ? millis() + durationMs : 0;
}

bool liveMonitorEnabled()
{
    if (liveMode && liveUntilMs > 0 && millis() >= liveUntilMs) {
        liveMode = false;
        liveUntilMs = 0;
    }
    return liveMode;
}

unsigned long getLiveMonitorRemainingMs()
{
    if (!liveMonitorEnabled() || liveUntilMs == 0) {
        return 0;
    }
    unsigned long now = millis();
    if (now >= liveUntilMs) {
        return 0;
    }
    return liveUntilMs - now;
}

void setupWebRoutes()
{
    server.on("/", []() {
        server.send(200, "text/plain", "soil-monitor online");
    });

    server.on("/json", []() {
        updateReadings();
        // Return channel 0 as a default for the simple /json endpoint
        String payload = buildReadingJson(0);
        server.send(200, "application/json", payload);
    });

    