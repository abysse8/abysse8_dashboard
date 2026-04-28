# MQTT Bus Contract

Simplified Sparkplug-inspired topic namespace for abysse8 embedded systems.
JSON payloads. No Protobuf.

---

## Principles

- The broker is dumb. It routes messages; it does not interpret them.
- Device identity lives on the device. The bus just carries announcements.
- Capabilities are declared by the device at birth, not hardcoded anywhere central.
- Workers subscribe to generic job topics. No project-specific routes.
- Large files (binaries, PDFs, datasets) travel over HTTP, not MQTT. MQTT carries the reference.

---

## Topic Namespace

```
bus/STATE/<host-id>           Host heartbeat. Retained. QoS 1.
bus/NBIRTH/<node-id>          Node birth announcement. Retained. QoS 1.
bus/NDEATH/<node-id>          Node death. Last Will and Testament. QoS 1.
bus/NDATA/<node-id>           Node telemetry. Not retained. QoS 0.
bus/NCMD/<node-id>            Command to a specific node. QoS 1.
bus/JOBS/REQUEST              Job fan-out to all workers. QoS 1.
bus/JOBS/CLAIM/<job-id>       Worker claims a job (optional, for dedup later).
bus/JOBS/COMPLETE/<job-id>    Job result. QoS 1.
bus/JOBS/FAILED/<job-id>      Job failure. QoS 1.
```

### QoS and Retention Rules

| Topic                    | Retained | QoS | Set by        |
|--------------------------|----------|-----|---------------|
| `bus/STATE/<host-id>`    | yes      | 1   | central host  |
| `bus/NBIRTH/<node-id>`   | yes      | 1   | device        |
| `bus/NDEATH/<node-id>`   | no       | 1   | broker (LWT)  |
| `bus/NDATA/<node-id>`    | no       | 0   | device        |
| `bus/NCMD/<node-id>`     | no       | 1   | any sender    |
| `bus/JOBS/REQUEST`       | no       | 1   | any requester |
| `bus/JOBS/COMPLETE/<id>` | no       | 1   | worker        |
| `bus/JOBS/FAILED/<id>`   | no       | 1   | worker        |

---

## LWT Registration

Every node MUST register its NDEATH as a Last Will and Testament at connect time.
The broker delivers it automatically if the node disconnects unexpectedly.

```
topic:   bus/NDEATH/<node-id>
payload: { "node_id": "<node-id>", "timestamp": null }
retain:  false
qos:     1
```

`timestamp: null` signals that the death was unclean (broker-delivered).
If the node shuts down cleanly, it publishes NDEATH itself with a real timestamp before disconnecting.

---

## Message Schemas

### `bus/STATE/<host-id>`

```json
{
  "host_id": "macbook",
  "status": "online",
  "timestamp": "2026-04-28T18:00:00Z"
}
```

`status` is `"online"` or `"offline"`. Host publishes `"offline"` as its own LWT.

---

### `bus/NBIRTH/<node-id>`

```json
{
  "node_id": "soil-monitor-01",
  "device_type": "esp8266",
  "firmware_version": "1.0.0",
  "ip": "192.168.0.199",
  "metrics": [
    { "name": "soil_moisture", "unit": "raw_adc", "datatype": "int" },
    { "name": "rssi",          "unit": "dBm",     "datatype": "int" }
  ],
  "commands": [
    "sensor.read",
    "sensor.stream.start",
    "sensor.stream.stop"
  ],
  "capabilities": [
    "sensor.soil.read",
    "sensor.soil.stream"
  ],
  "timestamp": "2026-04-28T18:00:00Z"
}
```

Workers and the host read this to know what the node can do.
The host marks all prior data from this node as stale when a new NBIRTH arrives.

---

### `bus/NDEATH/<node-id>`

```json
{
  "node_id": "soil-monitor-01",
  "timestamp": "2026-04-28T18:05:00Z"
}
```

`timestamp: null` = unclean disconnect (broker-delivered LWT).
Real timestamp = clean shutdown (node published it intentionally).
The host marks all metrics from this node as stale on receipt.

---

### `bus/NDATA/<node-id>`

```json
{
  "node_id": "soil-monitor-01",
  "timestamp": "2026-04-28T18:01:00Z",
  "metrics": {
    "soil_moisture": 612,
    "rssi": -67
  }
}
```

Metric names match what was declared in NBIRTH.
The host ignores metrics not declared in the node's birth message.

---

### `bus/NCMD/<node-id>`

```json
{
  "command": "sensor.stream.start",
  "params": {
    "duration_sec": 120
  },
  "request_id": "cmd-abc123"
}
```

`request_id` is optional. If present, the node echoes it in its next NDATA so the sender can correlate.

---

### `bus/JOBS/REQUEST`

```json
{
  "job_id": "job-abc123",
  "capability": "firmware.build",
  "requested_by": "iphone",
  "priority": 1,
  "input": {
    "repo": "git@central:esp8266-soil",
    "ref": "main",
    "board": "nodemcuv2"
  },
  "timestamp": "2026-04-28T18:00:00Z"
}
```

All workers subscribed to `bus/JOBS/REQUEST` receive this.
A worker executes it if it supports the `capability`. For now, duplicate execution is acceptable.

---

### `bus/JOBS/COMPLETE/<job-id>`

```json
{
  "job_id": "job-abc123",
  "worker_id": "macbook",
  "capability": "firmware.build",
  "result": {
    "artifact_ref": "http://central/artifacts/firmware-abc1234.bin"
  },
  "timestamp": "2026-04-28T18:02:00Z"
}
```

`artifact_ref` is an HTTP URL on the central host. Never a file path.

---

### `bus/JOBS/FAILED/<job-id>`

```json
{
  "job_id": "job-abc123",
  "worker_id": "macbook",
  "capability": "firmware.build",
  "error": "pio run exited with code 1",
  "timestamp": "2026-04-28T18:02:00Z"
}
```

---

## Known Capabilities

Capabilities are strings declared in NBIRTH and matched in job requests.
This list grows as devices and workers are added.

| Capability              | Provided by         | Description                        |
|-------------------------|---------------------|------------------------------------|
| `sensor.soil.read`      | soil-monitor-01     | Read 8-channel ADC soil moisture   |
| `sensor.soil.stream`    | soil-monitor-01     | Live 1Hz moisture stream           |
| `firmware.build`        | macbook / pi-worker | PlatformIO compile + binary output |
| `latex.compile`         | macbook             | LaTeX → PDF via pdflatex           |

---

## Device Identity

Each device is responsible for knowing its own `node_id`. It is not assigned by the broker.
Convention: `<type>-<location>-<index>`, e.g. `soil-monitor-01`, `camera-greenhouse-01`.
