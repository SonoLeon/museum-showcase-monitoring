# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

It is also the team's reference, and it grows with the code. The rules and formats are a draft until the kick-off call on 28 December 2026.

## Coding rules

The project ends with an oral exam, and each of us must be able to explain the code. Simple code is better than clever or complete code.

- Choose the simplest solution that works. Ask the team before adding a library or a service.
- Keep functions short, files a manageable size and names clear. Use a class only to hold state.
- Start every file with one to three lines that say why it exists and how it fits the rest. In Node-RED and Grafana, use the description field.
- Give every function a docstring of one or two sentences, with the units of its numbers.
- Write clearly more code than comments. Comment only what the code can't show, such as a reason or the source of a formula.
- Use exact versions of Docker images and libraries, never `latest`.
- Coding agents work step by step: write one small piece, run it, explain in plain words what it does and why, and only then continue. If a request needs complicated code, offer a simpler version first.

## Teamwork

| Part | Covers | Folders |
|---|---|---|
| A | Docker, broker and its logins, simulator, Node-RED: receive, check and save the readings | `mosquitto/`, `simulator/`, `node-red/receive/` |
| B | Configuration file, Node-RED: indicators, risk level, alerts by Telegram and e-mail | `config/`, `node-red/analyse/` |
| C | Database, all dashboards, settings page | `influxdb/`, `grafana/`, `settings-page/` |

- Edit only the folders of your part, and only your own service in `docker-compose.yml`. If another part has to change, tell its owner.
- Use one branch per task group in the time plan (such as `c2-grafana` for C2.1 and C2.2) and merge it by pull request. A reviews B, B reviews C, C reviews A.
- Write commit messages like `feat(mosquitto): add persistent MQTT broker to Docker Compose`.
- Passwords and tokens go only in `.env`, which git ignores. List their names in `.env.example`.
- When you build or change something, update the README and this file in the same pull request. Keep the README short, simple and easy for people to read. Details go in this file.

## Current state

The repo has only a basic Mosquitto setup, without logins (its comments call them "step 7"), a simulator with realistic values, an InfluxDB 2 container that sets itself up from `.env`, and a Grafana container that connects to it. Only the sample data script writes to InfluxDB, so the dashboards can be built early. [README.md](README.md) says how to start them. There are no tests yet.

The simulator plays the whole museum: every 5 seconds, each node in `config/museum.yaml` publishes all its quantities. It uses QoS 1, `online` and `offline` status, automatic reconnection and a clean stop. The messages also carry `seq`, a counter that shows when a reading is missing. It doesn't listen to `config/` and `cmd` messages or replay history yet.

- `museum.py` turns the file into a list of nodes.
- `climate.py` calculates the values. Outside and the rooms depend only on the time. A showcase moves slowly towards its room, so it remembers its last temperature and humidity, and a restart sets them back to the starting values. Silica gel keeps its humidity near the middle of the limits of its material. The lamps are on during the opening hours.
- `simulator.py` starts one MQTT client for each node, and adds a small sensor error to the values.

The numbers in the model are our estimates, not measurements. The main ones are at the top of `climate.py`. A new material needs only its limits in `museum.yaml`. The simulator reads them only when it starts, to choose the silica gel, and never sends them.

```bash
docker compose logs -f mosquitto    # follow the broker's log
docker compose restart mosquitto    # apply a change in mosquitto.conf
docker compose up -d --build simulator  # apply a change in simulator/
docker compose restart simulator    # apply a change in config/museum.yaml
docker compose down -v              # stop and delete the stored data
python influxdb/sample_data.py      # fill InfluxDB with made-up data
python simulator/climate.py         # print examples of the simulated climate, without MQTT
docker compose restart grafana      # load new or changed dashboard files
```

InfluxDB reads its user, password, organisation, bucket and token from `.env` only on the first start. To change them later, delete its volume, which also deletes the data.

Grafana loads the dashboards from `grafana/dashboards/` when it starts. Saving in the browser doesn't change these files: export the dashboard as JSON (classic format) and put it in that folder. Grafana is on port 3030, because Windows sometimes reserves 3000. For now it uses the InfluxDB admin token, until C4.1 adds a read-only one.

## Architecture

![Flowchart of the system](docs/architecture.svg)

- All readings travel over MQTT. Only Node-RED processes them and writes to InfluxDB. Grafana only reads from it.
- `config/museum.yaml` lists the rooms, the showcases and the limits of each material (UNI 10829, see our proposal). The limits look like the `config/thresholds` message, and a missing limit means "not relevant". A new showcase needs no code change, but a new quantity does.
- The settings page sends new limits and sampling rates over MQTT, so nothing has to restart.
- Node-RED runs as two containers, so A and B never edit the same flow file. `receive` checks and saves the readings, then publishes the good ones on `checked/`. `analyse` reads those and does the rest.
- `analyse` calculates the daily change, light dose, dew point and risk level, where the worst reading decides. It sends one alert per incident, with domain, sensor, location and condition.
- Later we add a humidity trend warning and the seal check: if a showcase follows its room, the seal is failing.
- Each sensor node has its own MQTT connection, because the broker can send only one "offline" message per connection.
- All clients use QoS 1. Each Node-RED connects with its own fixed client ID and without a clean session, so the broker keeps the messages while one is down.
- Calculations use the time in the message, not the time of arrival, because the simulator starts by replaying 7 days of history. Replayed readings cause no alerts.

## Shared formats

### In MQTT

Every topic starts with `heritage/<site>/<room>/<node>/`, for example `heritage/museum-aq/room-01/sc-02/data/rh`.

| Rest of the topic | Message |
|---|---|
| `data/<quantity>` | `{"id": "museum-aq/room-01/sc-02/rh", "ts": "2026-12-28T10:15:00Z", "value": 52.4, "unit": "%"}` |
| `checked/<quantity>` | The same message, only for readings that passed the checks |
| `status` (retained) | `online` or `offline` |
| `config/thresholds` (retained) | `{"rh": {"min": 45, "max": 60}, "temp": {"min": 19, "max": 24}}` |
| `config/sampling` (retained) | `{"seconds": 30}` |
| `cmd` | `{"cmd": "read_now"}` or `{"cmd": "scenario", "name": "leaking_seal"}` |

- **Nodes:** showcases are `sc-01`, `sc-02` and so on, the room's own sensors are `ambient`, and the weather station is `outdoor/station`.
- **Quantities:** `temp` (°C), `rh` (%), `lux` (lx), `uv` (µW/lm), `visitors` (persons). Times are in UTC.

### In InfluxDB

Everything is in the bucket `museum`. One row is one number, for example:

```
reading,domain=heritage,site=museum-aq,room=room-02,node=sc-05,material=textiles,quantity=rh value=44.59
```

- **Tags:** `domain`, `site`, `room`, `node`, `quantity` and, for showcases, `material`.
- **Field:** always `value`.

| Measurement | `quantity` | Written by |
|---|---|---|
| `reading` | the quantities above | A |
| `indicator` | `dew_point` (°C), `temp_change` (°C), `rh_change` (%), `light_dose` (lx·h) | B |
| `risk` | `level`: 0 good, 1 watch, 2 at risk, 3 critical | B |
| `alert` | the quantity that is wrong: 1 when the alert starts, 0 when it is solved | B |
| `status` | `online`: 1 online, 0 offline | B |

Not decided yet, so ask the team: whether every reading keeps the `seq` counter, when a reading counts as "watch" or "critical", the yearly light limits, the trend window, the sampling rate, and the version of Node-RED.
