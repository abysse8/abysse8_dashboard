#!/bin/bash
# Quick sanity check — publishes one NBIRTH and one NDATA, prints what arrives.
# Usage: ./test_bus.sh [broker-host]

HOST=${1:-localhost}

echo "Subscribing to bus/# on $HOST — press Ctrl+C to stop"
mosquitto_sub -h "$HOST" -t "bus/#" -v &
SUB_PID=$!
sleep 1

echo "Publishing test NBIRTH..."
mosquitto_pub -h "$HOST" -t "bus/NBIRTH/test-node-01" -r -q 1 -m '{
  "node_id": "test-node-01",
  "device_type": "test",
  "firmware_version": "0.0.1",
  "metrics": [{"name": "value", "unit": "raw", "datatype": "int"}],
  "commands": [],
  "capabilities": ["test.echo"],
  "timestamp": "'"$(date -u +%Y-%m-%dT%H:%M:%SZ)"'"
}'

sleep 1

echo "Publishing test NDATA..."
mosquitto_pub -h "$HOST" -t "bus/NDATA/test-node-01" -q 0 -m '{
  "node_id": "test-node-01",
  "timestamp": "'"$(date -u +%Y-%m-%dT%H:%M:%SZ)"'",
  "metrics": {"value": 42}
}'

sleep 2
kill $SUB_PID 2>/dev/null
echo "Done."
