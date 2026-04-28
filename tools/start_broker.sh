#!/bin/bash
mkdir -p /tmp/abysse8_mosquitto
mosquitto -c "$(dirname "$0")/mosquitto.conf"
