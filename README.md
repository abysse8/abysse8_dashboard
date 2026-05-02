# abysse8 Soil Moisture Dashboard

Unified dashboard for soil monitoring with modular structure.

## Quick Start Guide

### 1. Flash the Sensor Device (ESP8266)
1. Connect your ESP8266 to your computer via USB.
2. Update `firmware/soil-monitor-esp8266/include/secrets.h` with your WiFi and MQTT credentials.
   - **Crucial**: Use your laptop's LAN IP for `MQTT_HOST` (e.g., `192.168.1.x`), not `127.0.0.1`.
3. Open a terminal in `firmware/soil-monitor-esp8266/`.
4. Run the upload command:
   ```bash
   # Upload via USB (Default)
   pio run -t upload
   ```
5. Open the Serial Monitor to debug:
   ```bash
   pio device monitor
   ```

*Note: For OTA (Over-the-Air) updates later:* `pio run -e nodemcuv2_ota -t upload`

### 2. Install Local Dependencies
```bash
# Python dependencies
pip install -r requirements.txt

# Frontend dependencies
cd frontend && npm install && cd ..
```

### 3. Start the Services
Open 4 terminal tabs/windows:

1. **Terminal 1: MQTT Broker** (If not already running)
   ```bash
   brew services start mosquitto
   ```

2. **Terminal 2: Logger Worker** (Saves MQTT data to database)
   ```bash
   python workers/soil_logger.py
   ```

3. **Terminal 3: Backend API** (Serves data to frontend)
   ```bash
   cd backend && python app.py
   ```

4. **Terminal 4: Frontend Dashboard**
   ```bash
   cd frontend && npm run dev
   ```

## Structure
- `contracts/`: MQTT topic and payload specifications.
- `firmware/`: ESP8266 code matching the contracts.
- `bus/`: Python library for contract-based communication.
- `workers/`: Background processes (e.g., logging readings to SQLite).
- `backend/`: Flask API serving data to the frontend.
- `frontend/`: React dashboard.

## MQTT Contract

- **Soil Readings**: `growroom/soil/bed1/reading` (JSON)
- **Status**: `devices/soil-monitor-01/status` (Text: online/offline)
- **Heartbeat**: `devices/soil-monitor-01/heartbeat` (JSON)
