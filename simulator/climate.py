"""The climate model of the museum: the value of each quantity at a given time.

simulator.py asks it for the readings. Outside and the rooms depend only on the
time, while a showcase also remembers its last values.
"""
import math
import random

DAY_S = 24 * 3600  # seconds in a day
NOISE_STEP_S = 30 * 60  # seconds between two random points


def is_open(ts: float) -> bool:
    """Return True when the museum is open, from 9:00 to 18:00 UTC. ts is in seconds."""
    return 9 <= ts % DAY_S / 3600 < 18


# --- The causes: what makes the climate change ------------------------------

#day and night difference
def day_wave(ts: float) -> float:
    """Return a wave from -1 (at 03:00) to 1 (at 15:00 UTC), like the warmth of a day. ts is in seconds."""
    return math.sin(2 * math.pi * (ts / DAY_S - 0.375))


def slow_weather(ts: float) -> float:
    """Return a wave from -1 to 1 that lasts 5 days, like humid and dry periods. ts is in seconds."""
    return math.sin(2 * math.pi * ts / (5 * DAY_S))


def visitors(ts: float) -> int:
    """Return the persons in a room: none when closed, most at 13:30 UTC. ts is in seconds."""
    if not is_open(ts):
        return 0
    hour = ts % DAY_S / 3600
    return round(20 * math.sin(math.pi * (hour - 9) / 9))


def random_point(name: str, slot: int) -> float:
    """Return a random number from -1 to 1, always the same for the same name and slot."""
    return random.Random(f"{name}-{slot}").uniform(-1, 1)

#random noise
def smooth_noise(name: str, ts: float) -> float:
    """Return a value from -1 to 1 that moves in a straight line between two random points. ts is in seconds."""
    slot = int(ts // NOISE_STEP_S)
    part = ts % NOISE_STEP_S / NOISE_STEP_S  # 0 at the first point, almost 1 at the second
    start = random_point(name, slot)
    end = random_point(name, slot + 1)
    return start + (end - start) * part


# --- The places: an average value plus the effect of each cause ---------------
def outdoor_climate(ts: float) -> dict:
    """Return the temperature (°C) and humidity (%) outside. ts is in seconds."""
    return {"temp": 6 + 4 * day_wave(ts), "rh": 75 - 12 * day_wave(ts)}


def room_climate(room: str, ts: float) -> dict:
    """Return the temperature (°C), humidity (%) and visitors of a room. ts is in seconds."""
    people = visitors(ts)
    temp = 20.5 + day_wave(ts) + 0.05 * people
    # Warm air can hold more water, so the relative humidity falls when the room gets warmer
    rh = 50 - 3 * day_wave(ts) + 5 * slow_weather(ts) + 0.3 * people
    return {
        "temp": temp + 0.3 * smooth_noise(f"{room}-temp", ts),
        "rh": rh + smooth_noise(f"{room}-rh", ts),
        "visitors": people,
    }


def showcase_light(ts: float) -> dict:
    """Return the light (lx) and UV (µW/lm) in a showcase: the lamps are on when the museum is open. ts is in seconds."""
    if is_open(ts):
        return {"lux" : 45, "uv" : 60}
    else:
        return {"lux" : 0 , "uv" : 0}


# --- The showcase: it follows the room slowly ---------------------------------
# inside: the current value in the showcase. target: the value it moves towards
# tau_h: how slow the showcase is. hours: the time since the last calculation
def follow(inside: float, target: float, tau_h: float, hours: float) -> float:
    """Return the inside value after it moved towards the target. tau_h is the slowness in hours."""
    # Start from inside and add a part of the distance to the target.
    return inside + (target - inside) * hours / tau_h


# The humidity (%) that the silica gel keeps for each material
GEL_RH = {"drawings": 52, "textiles": 40, "metals": 39}


class Showcase:
    """The air inside a showcase. It remembers its last temperature and humidity."""

    def __init__(self, material: str):
        self.gel_rh = GEL_RH[material]
        self.temp = 20.5
        self.rh = self.gel_rh

    def update(self, room: dict, hours: float):
        """Calculate the new temperature (°C) and humidity (%) after some hours in the room's climate."""
        self.temp = follow(self.temp, room["temp"], 2, hours) #2 hours delay
        self.rh = follow(self.rh, room["rh"], 240, hours)
        self.rh = follow(self.rh, self.gel_rh, 24, hours) #The gel pulls self.rh towards self.gel_rh, with a slowness of 24 hours


if __name__ == "__main__":
    for hour in range(0, 24, 3): #we print 2 rooms, every 3 hours for a day
        for room in ("room-01", "room-02"):
            values = room_climate(room, hour * 3600)
            print(f"{hour:02}:00  {room}  {values['temp']:.1f} °C  {values['rh']:.1f} %  {values['visitors']} persons")

    # A showcase with textiles for 30 days: one calculation per hour, one line every 5 days
    showcase = Showcase("textiles")
    for hour in range(1, 30 * 24 + 1):
        showcase.update(room_climate("room-01", hour * 3600), 1)
        if hour % (5 * 24) == 0: #print every 5 days
            print(f"day {hour // 24}: {showcase.temp:.1f} °C  {showcase.rh:.1f} %")

    # The light just before and after the opening and closing times
    for hour in (8, 9, 17, 18):
        print(f"{hour:02}:00  {showcase_light(hour * 3600)}")
