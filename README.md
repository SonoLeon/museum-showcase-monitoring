# Museum showcase monitoring

An IoT system that watches the climate inside museum showcases. It measures temperature, humidity, light and UV, compares them with the limits for the object's material, shows everything on dashboards and sends an alert when something is wrong.

The key idea is to compare each showcase with its room. A good showcase keeps its humidity stable even when the room changes. If the inside starts to follow the room, the seal is probably failing.

The museum is simulated, so you need no hardware. The simulated rooms change with the time of day and the visitors, and each showcase follows its room slowly.

By Leonardo Pastorelli, Leire Toledano, and Matin Moradi, for the course Software Engineering for the Internet of Things (University of L'Aquila, 2026–2027).

## How it works

![The simulator and the settings page send messages to Mosquitto. Node-RED processes them, stores the results in InfluxDB for Grafana, and sends alerts by Telegram and e-mail.](docs/architecture.svg)

**This is mostly still a plan.** So far the repo has only a basic setup of Mosquitto, the simulator, InfluxDB and Grafana.

| Part | What it does | State |
|---|---|---|
| Mosquitto | Passes messages between the services (MQTT) | Basic setup |
| Simulator | Plays the rooms, showcases and outdoor weather | Basic setup |
| Node-RED | Checks the data, calculates the risk level, sends alerts | Planned |
| InfluxDB | Stores all readings | Basic setup |
| Grafana | Shows the dashboards | Basic setup |
| Settings page | Changes limits while the system is running | Planned |

When a part works, change its state to "Built".

## How to run

1. Copy `.env.example` to a new file called `.env`, and fill in your own passwords and token. Git ignores this file, so they stay on your computer.
2. Start [Docker Desktop](https://www.docker.com/products/docker-desktop/), then run this in the project folder. For now, it starts only Mosquitto, the simulator, InfluxDB and Grafana.

```bash
docker compose up -d    # start
docker compose down     # stop
```

Open these pages and log in with the user names and passwords from your `.env`:

- **Dashboards (Grafana):** http://localhost:3030
- **Database (InfluxDB):** http://localhost:8086

To fill the database with 7 days of made-up data, run `python influxdb/sample_data.py`.

The rooms, the showcases and the limits of each material are in [config/museum.yaml](config/museum.yaml). To add a showcase with one of these materials, write it under its room and run `docker compose restart simulator`.

## More details

Coding rules, teamwork and message formats are in [CLAUDE.md](CLAUDE.md).
