"""Reads config/museum.yaml and lists the sensor nodes to simulate.

simulator.py will start one MQTT client for each node in this list.
"""
import os

import yaml

CONFIG_PATH = os.getenv("CONFIG_PATH", "config/museum.yaml")

SHOWCASE_QUANTITIES = ["temp", "rh", "lux", "uv"]
AMBIENT_QUANTITIES = ["temp", "rh", "visitors"]
OUTDOOR_QUANTITIES = ["temp", "rh"]


def load_config() -> dict:
    """Return the content of museum.yaml as a dictionary."""
    with open(CONFIG_PATH, encoding="utf-8") as file:
        return yaml.safe_load(file)


def list_nodes(config: dict) -> list:
    """Return one dictionary per node: its room, name, quantities and, for showcases, the limits of the material."""
    nodes = [{"room": "outdoor", "node": "station", "quantities": OUTDOOR_QUANTITIES}]
    for room, showcases in config["rooms"].items():
        nodes.append({"room": room, "node": "ambient", "quantities": AMBIENT_QUANTITIES})
        for showcase, material in showcases.items():
            nodes.append({"room": room, "node": showcase, "quantities": SHOWCASE_QUANTITIES, "limits": config["materials"][material]})
    return nodes


if __name__ == "__main__":
    all_nodes = list_nodes(load_config())
    for node in all_nodes:
        print(node["room"], node["node"], node["quantities"], node.get("limits"))
    print(len(all_nodes), "nodes")