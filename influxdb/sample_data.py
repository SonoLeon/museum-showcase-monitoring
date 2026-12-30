"""Fills InfluxDB with 7 days of made-up readings, indicators and risk levels, so the dashboards can be built before real data arrives.
Run it from the project folder: python influxdb/sample_data.py
Running it again overwrites the same points and adds the newest ones."""

import math
import random
import time
import urllib.parse
import urllib.request

DAYS = 7
STEP = 600  # seconds between two readings

# Each showcase: its room, its material, its usual humidity (%) and how much it follows its room (0 to 1).
SHOWCASES = {
    "sc-01": ("room-01", "drawings", 52, 0.1),
    "sc-02": ("room-01", "drawings", 53, 0.1),
    "sc-03": ("room-01", "textiles", 40, 0.1),
    "sc-04": ("room-02", "textiles", 41, 0.1),
    "sc-05": ("room-02", "textiles", 47, 0.9),  # leaking seal
    "sc-06": ("room-02", "metals", 38, 0.1),
    "sc-07": ("room-03", "metals", 40, 0.1),
    "sc-08": ("room-03", "drawings", 51, 0.1),
}
ROOMS = ["room-01", "room-02", "room-03"]

# Lowest and highest humidity (%) for each material, from table 2 of our proposal.
RH_LIMITS = {"drawings": (45, 60), "textiles": (30, 50), "metals": (0, 50)}


def read_env():
    """Return the settings in .env as a dictionary."""
    with open(".env", encoding="utf-8") as file:
        lines = [line.strip() for line in file if "=" in line and not line.startswith("#")]
    return dict(line.split("=", 1) for line in lines)


def day_wave(ts):
    """Return -1 at 03:00 and 1 at 15:00 UTC, like the warmth of a day. ts is in seconds."""
    return math.sin(2 * math.pi * (ts / 86400 - 0.375))


def room_humidity_change(ts):
    """Return how far the room humidity (%) is from its usual value: a daily wave plus slow weather."""
    slow_weather = math.sin(2 * math.pi * ts / (5 * 86400))
    return 3 * day_wave(ts) + 5 * slow_weather


def is_open(ts):
    """Return True while the museum is open, from 09:00 to 18:00 UTC."""
    return 9 <= ts % 86400 / 3600 < 18


def outdoor_values(ts):
    """Return the temperature (°C) and humidity (%) at the weather station."""
    return {"temp": 6 + 4 * day_wave(ts), "rh": 75 - 12 * day_wave(ts)}


def room_values(ts):
    """Return the temperature (°C), humidity (%) and number of visitors in a room."""
    return {
        "temp": 20.5 + day_wave(ts),
        "rh": 50 + room_humidity_change(ts),
        "visitors": random.randint(0, 20) if is_open(ts) else 0,
    }


def showcase_values(ts, usual_rh, follow):
    """Return the values of a showcase: °C, %, lx and µW/lm. A high follow means a leaking seal."""
    light = 1 if is_open(ts) else 0
    return {
        "temp": 20.5 + 0.5 * day_wave(ts),
        "rh": usual_rh + follow * room_humidity_change(ts),
        "lux": 45 * light,
        "uv": 60 * light,
    }


def dew_point(temp, rh):
    """Return the temperature (°C) at which water condenses, from °C and % (Magnus formula)."""
    x = math.log(rh / 100) + 17.62 * temp / (243.12 + temp)
    return 243.12 * x / (17.62 - x)


def indicator_values(ts, usual_rh, follow):
    """Return the dew point (°C), the change in the last 24 hours (°C and %) and today's light dose (lx·h)."""
    last_24h = [showcase_values(t, usual_rh, follow) for t in range(ts - 86400, ts + 1, STEP)]
    temps = [values["temp"] for values in last_24h]
    humidities = [values["rh"] for values in last_24h]
    midnight = ts - ts % 86400
    light = [showcase_values(t, usual_rh, follow)["lux"] for t in range(midnight, ts, STEP)]
    return {
        "dew_point": dew_point(temps[-1], humidities[-1]),
        "temp_change": max(temps) - min(temps),
        "rh_change": max(humidities) - min(humidities),
        "light_dose": sum(light) * STEP / 3600,
    }


def risk_level(rh, material):
    """Return 0 good, 1 watch, 2 at risk or 3 critical, from the humidity (%) only.
    The steps of 2 % and 3 % are made up, until the team decides the real ones."""
    low, high = RH_LIMITS[material]
    beyond = max(low - rh, rh - high)
    if beyond > 3:
        return 3
    if beyond > 0:
        return 2
    if beyond > -2:
        return 1
    return 0


def to_lines(measurement, ts, room, node, values, material=None):
    """Return one line of InfluxDB text per quantity. Readings get a little sensor noise."""
    tags = f"domain=heritage,site=museum-aq,room={room},node={node}"
    if material:
        tags += f",material={material}"
    lines = []
    for quantity, value in values.items():
        if measurement == "reading" and quantity != "visitors":
            value *= random.uniform(0.995, 1.005)
        lines.append(f"{measurement},{tags},quantity={quantity} value={value:.2f} {ts}")
    return lines


def make_data():
    """Return the data of all nodes for the last DAYS days, as lines of InfluxDB text."""
    end = int(time.time()) // STEP * STEP
    lines = []
    for ts in range(end - DAYS * 86400, end + 1, STEP):
        lines += to_lines("reading", ts, "outdoor", "station", outdoor_values(ts))
        for room in ROOMS:
            lines += to_lines("reading", ts, room, "ambient", room_values(ts))
        for node, (room, material, usual_rh, follow) in SHOWCASES.items():
            values = showcase_values(ts, usual_rh, follow)
            indicators = indicator_values(ts, usual_rh, follow)
            risk = {"level": risk_level(values["rh"], material)}
            lines += to_lines("reading", ts, room, node, values, material)
            lines += to_lines("indicator", ts, room, node, indicators, material)
            lines += to_lines("risk", ts, room, node, risk, material)
    return lines


def write_to_influxdb(lines):
    """Send the lines to the InfluxDB on this computer. Times are in seconds."""
    env = read_env()
    query = urllib.parse.urlencode(
        {"org": env["INFLUXDB_ORG"], "bucket": env["INFLUXDB_BUCKET"], "precision": "s"}
    )
    request = urllib.request.Request(
        f"http://localhost:8086/api/v2/write?{query}",
        data="\n".join(lines).encode(),
        headers={"Authorization": f"Token {env['INFLUXDB_ADMIN_TOKEN']}"},
    )
    urllib.request.urlopen(request, timeout=60)


if __name__ == "__main__":
    data = make_data()
    write_to_influxdb(data)
    print(f"Wrote {len(data)} rows.")
