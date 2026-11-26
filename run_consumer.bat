@echo off
echo ============================================================
echo   Flow 1: Python Kafka CDC Consumer
echo ============================================================
echo Starting Python Kafka Consumer inside Docker...
docker run --rm -it --network ite-net -v "%cd%:/app" -w /app python:3.11-slim bash -c "pip install -q confluent-kafka fastavro && python flow1_kafka_consumer.py"
pause
