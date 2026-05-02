import sqlite3
import json
import numpy as np
import os
from pathlib import Path
from datetime import datetime, timedelta

DB_PATH = Path(__file__).parent.parent / "data" / "soil_monitor.db"
OUTPUT_PATH = Path(__file__).parent.parent / "data" / "predictions.json"

def load_data(sensor_name, limit=500):
    if not DB_PATH.exists():
        return [], []
    
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    cursor.execute("""
        SELECT received_at, value 
        FROM sensor_readings 
        WHERE sensor = ? 
        ORDER BY received_at DESC 
        LIMIT ?
    """, (sensor_name, limit))
    rows = cursor.fetchall()
    conn.close()
    
    if not rows:
        return [], []
    
    # Reverse to get chronological order
    rows.reverse()
    
    timestamps = [datetime.fromisoformat(r[0]).timestamp() for r in rows]
    values = [r[1] for r in rows]
    
    return timestamps, values

def predict_linear(timestamps, values, future_seconds=3600, points=10):
    if len(timestamps) < 2:
        return []
    
    # Simple linear regression
    x = np.array(timestamps)
    y = np.array(values)
    
    # Normalize x to avoid large numbers issues
    x0 = x[0]
    x_norm = x - x0
    
    poly = np.polyfit(x_norm, y, 1)
    slope, intercept = poly
    
    last_t = timestamps[-1]
    future_t = np.linspace(last_t + 1, last_t + future_seconds, points)
    future_t_norm = future_t - x0
    
    future_v = slope * future_t_norm + intercept
    
    predictions = []
    for t, v in zip(future_t, future_v):
        predictions.append({
            "timestamp": datetime.fromtimestamp(t).isoformat(),
            "value": float(v),
            "sensor": "predicted_linear"
        })
    return predictions

def run_analysis():
    sensors = ["soil_1", "soil_2"] # Could be dynamic
    all_predictions = {}
    
    for sensor in sensors:
        timestamps, values = load_data(sensor)
        if timestamps:
            preds = predict_linear(timestamps, values)
            all_predictions[sensor] = preds
            print(f"Generated {len(preds)} predictions for {sensor}")
    
    if all_predictions:
        with open(OUTPUT_PATH, 'w') as f:
            json.dump(all_predictions, f, indent=2)
        print(f"Saved predictions to {OUTPUT_PATH}")

if __name__ == "__main__":
    run_analysis()
