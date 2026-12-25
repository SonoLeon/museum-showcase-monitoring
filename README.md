# Museum showcase monitoring

An IoT system that watches the climate inside museum showcases. It measures temperature, humidity, light and UV, compares them with the limits for the object's material, shows everything on dashboards and sends an alert when something is wrong.

The key idea is to compare each showcase with its room. A good showcase keeps its humidity stable even when the room changes. If the inside starts to follow the room, the seal is probably failing.

The museum is simulated, so you need no hardware.

By Leonardo Pastorelli, Leire Toledano, and Matin Moradi, for the course Software Engineering for the Internet of Things (University of L'Aquila, 2026–2027).

## How it works

![The simulator and the settings page send messages to Mosquitto. Node-RED processes them, stores the results in InfluxDB for Grafana, and sends alerts by Telegram and e-mail.](docs/architecture.svg)

**Nothing is built yet.** This is the plan. So far the repo has only a basic Mosquitto setup.

| Part | What it does | State |
|---|---|---|
| Mosquitto | Passes messages between the services (MQTT) | Basic setup |
| Simulator | Plays the rooms, showcases and outdoor weather | Planned |
| Node-RED | Checks the data, calculates the risk level, sends alerts | Planned |
| InfluxDB | Stores all readings | Planned |
| Grafana | Shows the dashboards | Planned |
| Settings page | Changes limits while the system is running | Planned |

When a part works, change its state to "Built".

## How to run

Start [Docker Desktop](https://www.docker.com/products/docker-desktop/), then run this in the project folder. For now, it starts only Mosquitto.

```bash
docker compose up -d    # start
docker compose down     # stop
```

## More details

Coding rules, teamwork and message formats are in [CLAUDE.md](CLAUDE.md).
