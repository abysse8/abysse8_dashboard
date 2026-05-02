import paho.mqtt.client as mqtt
import json
import sys
import os

# Add parent directory to path to import bus and backend
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from bus.validate import validate_payload
from backend.database import save_reading, update_device_status, init_db, clear_db

MQTT_HOST = os.getenv('MQTT_HOST', '127.0.0.1')
MQTT_PORT = int(os.getenv('MQTT_PORT', 1883))
MQTT_USER = os.getenv('MQTT_USER')
MQTT_PASS = os.getenv('MQTT_PASS') or os.getenv('MQTT_PASSWORD')

def on_connect(client, userdata, flags, rc):
    print(f"Connected with result code {rc}")
    client.subscribe("devices/+/status")
    client.subscribe("devices/+/heartbeat")
    client.subscribe("growroom/soil/+/reading")

def on_message(client, userdata, msg):
    topic = msg.topic
    payload_str = msg.payload.decode()
    print(f"Received {topic}: {payload_str}")

    try:
        if "status" in topic:
            # Status is text
            device_id = topic.split('/')[1]
            update_device_status(device_id, payload_str)
        elif "heartbeat" in topic:
            payload = json.loads(payload_str)
            validate_payload("heartbeat", payload)
            update_device_status(payload['device_id'], 'online')
        elif "reading" in topic:
            payload = json.loads(payload_str)
            validate_payload("soil_reading", payload)
            
            channel = payload.get('channel', 0)
            if channel not in [0, 1, 2]:
                print(f"Skipping channel {channel} (not in [0, 1, 2])")
                return

            save_reading(
                payload['device_id'],
                payload['bed_id'],
                payload.get('channel', 0),
                payload['moisture_raw']
            )
    except Exception as e:
        print(f"Error processing message: {e}")

if __name__ == "__main__":
    init_db()
    clear_db()
    client = mqtt.Client()
    if MQTT_USER:
        client.username_pw_set(MQTT_USER, MQTT_PASS)
    
    client.on_connect = on_connect
    client.on_message = on_message

    client.connect(MQTT_HOST, MQTT_PORT, 60)
    client.loop_forever()
