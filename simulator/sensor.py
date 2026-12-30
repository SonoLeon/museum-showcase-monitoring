"""Minimal sensor simulator: one relative-humidity sensor in showcase sc-01.

Publishes a random reading every PUBLISH_INTERVAL_S seconds following the
project conventions (topic, JSON payload, QoS 1, retained online/offline status).
"""
import json
import os
import random
import time
from datetime import datetime, timezone
import signal
import paho.mqtt.client as mqtt

# --- Configuration from environment variables -------------------------------
# Defaults are the values used inside Docker Compose; override them on the Mac.
MQTT_HOST = os.getenv("MQTT_HOST", "mosquitto")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
PUBLISH_INTERVAL_S = float(os.getenv("PUBLISH_INTERVAL_S", "5"))

# --- Identity of this node ----------------------------------------------------
SITE = "museum-aq"
ROOM = "room-01"
NODE = "sc-01"
QUANTITY = "rh"
UNIT = "%"

BASE_TOPIC = f"heritage/{SITE}/{ROOM}/{NODE}"
DATA_TOPIC = f"{BASE_TOPIC}/data/{QUANTITY}"
STATUS_TOPIC = f"{BASE_TOPIC}/status"


# --- Payload ------------------------------------------------------------------
def utc_now_iso() -> str:
    """Current UTC time as ISO 8601 with milliseconds and 'Z' suffix."""
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def read_value() -> float:
    """Current humidity in % (random for now; step 6 replaces this with the model)."""
    return round(random.uniform(45.0, 55.0), 1)


def build_payload(value: float, seq: int) -> str:
    """JSON string with the following fields: id, value, unit, ts, seq."""
    return json.dumps({
        "id": f"{SITE}/{ROOM}/{NODE}/{QUANTITY}",
        "value": value,
        "unit": UNIT,
        "ts": utc_now_iso(),
        "seq": seq,
    })


# --- MQTT callbacks (run in the network thread) -------------------------------
def on_connect(client, userdata, flags, reason_code, properties):
    """Called after every (re)connection attempt."""
    if reason_code.is_failure:
        print(f"connection failed: {reason_code}", flush=True)
        return
    print(f"connected to {MQTT_HOST}:{MQTT_PORT}", flush=True)
    # Published on EVERY connection: during an interruption the broker may have
    # published our will ("offline"), so we must overwrite it.
    client.publish(STATUS_TOPIC, "online", qos=1, retain=True)


def on_disconnect(client, userdata, flags, reason_code, properties):
    """Called when the connection is lost or closed; the loop reconnects by itself."""
    print(f"disconnected: {reason_code}", flush=True)


# --- Main ---------------------------------------------------------------------
def main() -> None:
    """Connect to the broker and publish a reading every PUBLISH_INTERVAL_S seconds, until stopped."""
    # "docker stop" sends SIGTERM: handle it like Ctrl+C, so the finally block runs
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"sim-{NODE}")
    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    # The will travels inside the CONNECT packet, so it must be set before connecting.
    client.will_set(STATUS_TOPIC, "offline", qos=1, retain=True)
    client.reconnect_delay_set(min_delay=1, max_delay=30)
    # connect_async + loop_start: the network thread connects, and keeps
    # retrying, even if the broker is not up yet.
    client.connect_async(MQTT_HOST, MQTT_PORT, keepalive=30)
    client.loop_start()

    seq = 0
    try:
        while True:
            seq += 1
            value = read_value()
            # QoS 1: at least once. Not retained: readings are a stream, not a state.
            info = client.publish(DATA_TOPIC, build_payload(value, seq), qos=1)
            # rc 0 = sent; rc 4 = not connected, kept in memory and sent on reconnect
            print(f"seq={seq} value={value} rc={info.rc}", flush=True)
            time.sleep(PUBLISH_INTERVAL_S)
    except KeyboardInterrupt:
        print("stopping", flush=True)
    finally:
        # A clean disconnect does NOT trigger the will: publish "offline" ourselves
        # and wait for the broker's acknowledgement before disconnecting.
        if client.is_connected():
            client.publish(STATUS_TOPIC, "offline", qos=1, retain=True).wait_for_publish(timeout=5)
        client.disconnect()
        client.loop_stop()


if __name__ == "__main__":
    main()
