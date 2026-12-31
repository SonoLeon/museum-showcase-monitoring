# Builds the simulator's image: Python, its MQTT library and our script,
# so it runs the same way on every computer. Used by docker-compose.yml.
FROM python:3.12.16-slim

WORKDIR /app

# Dependencies first: this layer is rebuilt only when requirements.txt changes
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY climate.py museum.py simulator.py ./

CMD ["python", "simulator.py"]