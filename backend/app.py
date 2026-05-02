from flask import Flask, jsonify, request
from flask_cors import CORS
from backend.database import get_db, init_db
import os
import paho.mqtt.publish as publish

app = Flask(__name__)
CORS(app)

MQTT_HOST = os.getenv('MQTT_HOST', '127.0.0.1')
MQTT_PORT = int(os.getenv('MQTT_PORT', 1883))

@app.route('/api/livemonitor', methods=['POST'])
@app.route('/livemonitor', methods=['POST'])
def toggle_live():
    data = request.json
    device_id = data.get('device_id')
    action = data.get('action')
    
    if not device_id or not action:
        return jsonify({"error": "device_id and action required"}), 400
    
    topic = f"devices/{device_id}/commands"
    import json
    payload = {"command": "start_livemonitor" if action == "start" else "stop_livemonitor", "duration": 120}
    
    try:
        publish.single(topic, json.dumps(payload), hostname=MQTT_HOST, port=MQTT_PORT)
        return jsonify({"ok": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 503

@app.route('/api/health', methods=['GET'])
@app.route('/health', methods=['GET'])
def health():
    return jsonify({"status": "ok", "ok": True})

@app.route('/api/devices', methods=['GET'])
@app.route('/devices', methods=['GET'])
def list_devices():
    conn = get_db()
    devices = conn.execute('SELECT * FROM devices').fetchall()
    conn.close()
    # Map device_id to id for frontend compatibility
    return jsonify([{"id": d['device_id'], "online": d['status'] == 'online', "last_seen": d['last_seen']} for d in devices])

@app.route('/api/readings', methods=['GET'])
@app.route('/readings', methods=['GET'])
def list_readings():
    device_id = request.args.get('device_id')
    limit = request.args.get('limit', 100, type=int)

    conn = get_db()
    if device_id:
        rows = conn.execute(
            'SELECT device_id, bed_id, channel, moisture_raw, received_at FROM soil_readings WHERE device_id = ? ORDER BY received_at DESC LIMIT ?',
            (device_id, limit)
        ).fetchall()
    else:
        rows = conn.execute(
            'SELECT device_id, bed_id, channel, moisture_raw, received_at FROM soil_readings ORDER BY received_at DESC LIMIT ?',
            (limit,)
        ).fetchall()
    conn.close()

    return jsonify([dict(r) for r in rows])

if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', port=3001)
