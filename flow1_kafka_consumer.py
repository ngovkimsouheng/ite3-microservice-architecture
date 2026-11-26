import json
import logging
import os
import struct
import io
import time
import urllib.request

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

KAFKA_AVAILABLE = False
try:
    from confluent_kafka import Consumer, KafkaError
    KAFKA_AVAILABLE = True
except (ImportError, Exception) as e:
    KAFKA_AVAILABLE = False
    logging.warning(f"Note: Native confluent-kafka not available ({e}).")

FASTAVRO_AVAILABLE = False
try:
    import fastavro
    FASTAVRO_AVAILABLE = True
except ImportError:
    FASTAVRO_AVAILABLE = False

# ═══════════════════════════════════════════════════════════════
# 1. Consumer Configuration (Flow 1)
# ═══════════════════════════════════════════════════════════════
KAFKA_CONF = {
    'bootstrap.servers': 'istad-kafka-1:9090,istad-kafka-2:9090,istad-kafka-3:9090',
    'group.id': 'databricks-python-bronze-consumer',
    'auto.offset.reset': 'earliest',
    'enable.auto.commit': False,  # Manual Offset Management
}

TOPIC = 'cdc.public.customers'
SCHEMA_REGISTRY_URL = 'http://istad-schema-registry:8081'
_schema_cache = {}

# ═══════════════════════════════════════════════════════════════
# 2. Universal Message Decoder
# ═══════════════════════════════════════════════════════════════
def decode_message(raw_bytes):
    if raw_bytes is None or len(raw_bytes) == 0:
        return None

    # Try Avro decoding if magic byte is 0x00
    if raw_bytes[0] == 0 and len(raw_bytes) >= 5 and FASTAVRO_AVAILABLE:
        try:
            schema_id = struct.unpack('>I', raw_bytes[1:5])[0]
            if schema_id not in _schema_cache:
                url = f"{SCHEMA_REGISTRY_URL}/schemas/ids/{schema_id}"
                req = urllib.request.urlopen(url, timeout=3)
                data = json.loads(req.read().decode('utf-8'))
                schema_json = json.loads(data['schema']) if isinstance(data.get('schema'), str) else data['schema']
                _schema_cache[schema_id] = fastavro.parse_schema(schema_json)
            schema = _schema_cache[schema_id]
            return fastavro.schemaless_reader(io.BytesIO(raw_bytes[5:]), schema)
        except Exception:
            pass

    # Try JSON decoding
    try:
        val_str = raw_bytes.decode('utf-8', errors='ignore')
        start_idx = val_str.find('{')
        if start_idx != -1:
            return json.loads(val_str[start_idx:])
    except Exception:
        pass

    return None

# ═══════════════════════════════════════════════════════════════
# 3. CDC Event Transformation
# ═══════════════════════════════════════════════════════════════
def transform_cdc_event(payload):
    op = payload.get('op')
    before = payload.get('before') or {}
    after = payload.get('after') or {}
    ts_ms = payload.get('ts_ms')

    # Coalesce ID: after (insert/update) or before (delete)
    record_id = after.get('id') if after.get('id') is not None else before.get('id')

    return {
        "id": record_id,
        "name": after.get('name'),
        "email": after.get('email'),
        "city": after.get('city'),
        "op": op,
        "ts_ms": ts_ms
    }

# ═══════════════════════════════════════════════════════════════
# 4. Ingest into Bronze Storage File
# ═══════════════════════════════════════════════════════════════
def ingest_record_to_bronze(event, output_file="bronze_customer_events.json"):
    with open(output_file, "a", encoding="utf-8") as f:
        f.write(json.dumps(event) + "\n")

# ═══════════════════════════════════════════════════════════════
# 5. Main Real-time Consumer Loop
# ═══════════════════════════════════════════════════════════════
def run_real_consumer():
    consumer = Consumer(KAFKA_CONF)
    consumer.subscribe([TOPIC])

    logging.info("=" * 65)
    logging.info("🔹 FLOW 1: PYTHON KAFKA CDC CONSUMER & BRONZE INGESTION 🔹")
    logging.info("=" * 65)
    logging.info(f"✅ Subscribed to topic: {TOPIC}")
    logging.info(f"⚙️  Brokers: {KAFKA_CONF['bootstrap.servers']}")
    logging.info(f"⚙️  Group ID: {KAFKA_CONF['group.id']}")
    logging.info(f"⚙️  Offset reset: earliest (uses committed offset, then listens live)")
    logging.info(f"⚙️  Manual offset commit: enabled")
    logging.info("-" * 65)
    logging.info("🎧 READY! Go to PostgreSQL and do an INSERT, UPDATE, or DELETE...")
    logging.info("-" * 65)

    seen_keys = set()

    try:
        while True:
            msg = consumer.poll(timeout=1.0)
            if msg is None:
                continue

            if msg.error():
                if msg.error().code() == KafkaError._PARTITION_EOF:
                    continue
                else:
                    logging.error(f"Kafka error: {msg.error()}")
                    break

            if msg.value() is None:
                continue

            decoded = decode_message(msg.value())
            if decoded is None:
                continue

            payload = decoded.get('payload', decoded)
            event = transform_cdc_event(payload)

            if event['id'] is None and event['op'] is None:
                continue

            # Deduplication key
            event_key = f"{event['id']}_{event['ts_ms']}_{event['op']}"
            if event_key in seen_keys:
                continue
            seen_keys.add(event_key)

            # 1. Immediately log the live event
            op_label = "INSERT" if event['op'] in ('c', 'r') else ("UPDATE" if event['op'] == 'u' else "DELETE")
            logging.info(
                f"📥 [{op_label}] ID={event['id']} | Name={event['name']} | "
                f"City={event['city']} | Offset={msg.offset()}"
            )

            # 2. Immediately write to bronze_customer_events.json
            ingest_record_to_bronze(event)
            logging.info(f"✅ Appended to bronze_customer_events.json")

            # 3. Commit offset to Kafka
            consumer.commit()
            logging.info(f"💾 Offset {msg.offset()} manually committed")
            print()  # Empty line for clean readability

    except KeyboardInterrupt:
        logging.info("\nConsumer stopped by user.")
    finally:
        consumer.close()

if __name__ == '__main__':
    run_real_consumer()
