"""Simulates all the sensor nodes of the museum.

Starts one MQTT client per node listed in config/museum.yaml. Each node publishes
its readings every PUBLISH_INTERVAL_S seconds and its online/offline status.
"""
import json
import os
import random
import signal
import time
from datetime import datetime, timezone

import paho.mqtt.client as mqtt

import museum

MQTT_HOST = os.getenv("MQTT_HOST", "mosquitto")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
PUBLISH_INTERVAL_S = float(os.getenv("PUBLISH_INTERVAL_S", "5"))

UNITS = {"temp": "°C", "rh": "%", "lux": "lx", "uv": "µW/lm", "visitors": "persons"}
# Lowest and highest random value that a sensor produces, in the units above.
# Only until the realistic model replaces them; they are not the limits in museum.yaml.
RANDOM_RANGES = {"temp": (19, 24), "rh": (45, 55), "lux": (0, 50), "uv": (0, 75), "visitors": (0, 20)}


def utc_now_iso() -> str:
    """Current UTC time as ISO 8601 with milliseconds and 'Z' suffix."""
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def read_value(quantity: str) -> int:
    """Return a random value for this quantity, in its unit from UNITS."""
    low, high = RANDOM_RANGES[quantity]
    return random.randint(low, high)


class SensorNode:
    """One simulated node, with its own MQTT connection and message counter."""

    def __init__(self, site: str, room: str, name: str, quantities: list):
        """Prepare the MQTT client of this node, without connecting yet."""
        self.id = f"{site}/{room}/{name}"
        self.topic = f"heritage/{self.id}"
        self.quantities = quantities
        self.seq = 0
        # The room is part of the client ID, because every room has a node called "ambient"
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"sim-{room}-{name}")
        self.client.on_connect = self.on_connect
        self.client.on_disconnect = self.on_disconnect
        # The will travels inside the CONNECT packet, so it must be set before connecting.
        self.client.will_set(f"{self.topic}/status", "offline", qos=1, retain=True)
        self.client.reconnect_delay_set(min_delay=1, max_delay=30)

    def on_connect(self, client, userdata, flags, reason_code, properties):
        """Publish "online" after every (re)connection, to overwrite the will."""
        if reason_code.is_failure:
            print(f"{self.id} connection failed: {reason_code}", flush=True)
            return
        print(f"{self.id} connected", flush=True)
        self.client.publish(f"{self.topic}/status", "online", qos=1, retain=True)

    def on_disconnect(self, client, userdata, flags, reason_code, properties):
        """Report a lost or closed connection; the network thread reconnects by itself."""
        print(f"{self.id} disconnected: {reason_code}", flush=True)

    def start(self):
        """Connect in the background, retrying if the broker is not up yet."""
        self.client.connect_async(MQTT_HOST, MQTT_PORT, keepalive=30)
        self.client.loop_start()

    def publish_readings(self):
        """Publish one reading for each quantity of this node."""
        self.seq += 1
        for quantity in self.quantities:
            payload = json.dumps({
                "id": f"{self.id}/{quantity}",
                "value": read_value(quantity),
                "unit": UNITS[quantity],
                "ts": utc_now_iso(),
                "seq": self.seq,
            })
            # Not retained: readings are a stream, not a state.
            self.client.publish(f"{self.topic}/data/{quantity}", payload, qos=1)

    def stop(self):
        """Publish "offline", because a clean disconnect does not trigger the will, then disconnect."""
        if self.client.is_connected():
            info = self.client.publish(f"{self.topic}/status", "offline", qos=1, retain=True)
            info.wait_for_publish(timeout=5)
        self.client.disconnect()
        self.client.loop_stop()


def main() -> None:
    """Start all the nodes and publish their readings every PUBLISH_INTERVAL_S seconds, until stopped."""
    # "docker stop" sends SIGTERM: handle it like Ctrl+C, so the finally block runs
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    config = museum.load_config()
    nodes = []
    for node in museum.list_nodes(config):
        nodes.append(SensorNode(config["site"], node["room"], node["node"], node["quantities"]))
    for node in nodes:
        node.start()
    try:
        while True:
            for node in nodes:
                node.publish_readings()
            print(f"published the readings of {len(nodes)} nodes", flush=True)
            time.sleep(PUBLISH_INTERVAL_S)
    except KeyboardInterrupt:
        print("stopping", flush=True)
    finally:
        for node in nodes:
            node.stop()


if __name__ == "__main__":
    main()
