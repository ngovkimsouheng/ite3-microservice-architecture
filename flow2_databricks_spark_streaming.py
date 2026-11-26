# =============================================================================
# FLOW 2: Kafka Connector → Databricks Spark Structured Streaming
# =============================================================================
# This notebook is designed to run in Databricks Community Edition.
# Copy-paste each cell into a Databricks notebook.
# =============================================================================

# ─── CELL 1: Configuration ───────────────────────────────────────────────────
# Kafka and topic configuration
# In Databricks Community, Kafka must be reachable (use ngrok or public IP)
KAFKA_BOOTSTRAP_SERVERS = "YOUR_NGROK_OR_PUBLIC_IP:29092"  # e.g., "0.tcp.ap.ngrok.io:12345"
KAFKA_TOPIC = "cdc.public.customers"

# ─── CELL 2: Read from Kafka (Spark Structured Streaming) ────────────────────
# This creates a streaming DataFrame that subscribes to the Kafka topic
kafka_df = (
    spark.readStream
    .format("kafka")                                         # Use Kafka as data source
    .option("kafka.bootstrap.servers", KAFKA_BOOTSTRAP_SERVERS)  # Kafka broker address
    .option("subscribe", KAFKA_TOPIC)                        # Subscribe to CDC topic
    .option("startingOffsets", "earliest")                    # Read from the beginning
    .option("failOnDataLoss", "false")                       # Don't fail if data is deleted
    .load()
)

# Display schema to show Kafka message structure
kafka_df.printSchema()
# root
#  |-- key: binary
#  |-- value: binary          <-- CDC event JSON lives here
#  |-- topic: string
#  |-- partition: integer
#  |-- offset: long           <-- Kafka offset for checkpointing
#  |-- timestamp: timestamp
#  |-- timestampType: integer

# ─── CELL 3: Parse CDC Events (Extract & Transform) ──────────────────────────
from pyspark.sql.functions import col, from_json, expr, current_timestamp, lit
from pyspark.sql.types import StructType, StructField, StringType, IntegerType, LongType

# Define the schema that matches Debezium CDC payload
# This matches what Debezium produces for the customers table
cdc_payload_schema = StructType([
    StructField("before", StructType([
        StructField("id", IntegerType()),
        StructField("name", StringType()),
        StructField("email", StringType()),
        StructField("city", StringType()),
    ])),
    StructField("after", StructType([
        StructField("id", IntegerType()),
        StructField("name", StringType()),
        StructField("email", StringType()),
        StructField("city", StringType()),
    ])),
    StructField("op", StringType()),        # 'c'=INSERT, 'u'=UPDATE, 'd'=DELETE
    StructField("ts_ms", LongType()),       # Timestamp of the change
])

# Wrap in envelope (Debezium sends {schema: ..., payload: ...})
cdc_envelope_schema = StructType([
    StructField("payload", cdc_payload_schema)
])

# Parse the binary Kafka value → JSON string → structured columns
parsed_df = (
    kafka_df
    .selectExpr("CAST(value AS STRING) as json_value", "offset", "timestamp as kafka_timestamp")
    .select(
        from_json(col("json_value"), cdc_envelope_schema).alias("data"),
        col("offset"),
        col("kafka_timestamp")
    )
    .select("data.payload.*", "offset", "kafka_timestamp")
)

parsed_df.printSchema()

# ─── CELL 4: Ingest into BRONZE Layer (Raw CDC Events) ───────────────────────
# Bronze = raw, unprocessed data, exactly as received from Kafka
# We keep ALL events (INSERT, UPDATE, DELETE) with their operation type

bronze_df = (
    parsed_df
    .select(
        # Coalesce ID from after (for INSERT/UPDATE) or before (for DELETE)
        expr("COALESCE(after.id, before.id)").alias("id"),
        col("after.name").alias("name"),
        col("after.email").alias("email"),
        col("after.city").alias("city"),
        col("op"),                               # Operation type
        col("ts_ms"),                            # CDC timestamp
        col("offset").alias("kafka_offset"),     # For deduplication
        col("kafka_timestamp"),                  # When Kafka received it
        current_timestamp().alias("ingested_at") # When we processed it
    )
)

# Write Bronze layer to Delta table with CHECKPOINTING
# Checkpointing = Spark remembers which Kafka offsets it already processed
#                  so if the job restarts, it won't re-process old data
bronze_query = (
    bronze_df.writeStream
    .format("delta")                             # Delta Lake format
    .outputMode("append")                        # Append new records
    .option("checkpointLocation", "/tmp/checkpoints/bronze_customers")  # Checkpoint!
    .toTable("default.bronze_customers_cdc")     # Save as Delta table
)

print("✅ Bronze streaming query started! Writing raw CDC events to: default.bronze_customers_cdc")

# ─── CELL 5: Verify Bronze Table ─────────────────────────────────────────────
# Stop the stream after some data arrives, then query the Bronze table
# (In a real scenario, you'd let it run continuously)
import time
time.sleep(30)  # Wait 30 seconds for data to arrive
bronze_query.stop()

# Check Bronze table contents
display(spark.sql("SELECT * FROM default.bronze_customers_cdc ORDER BY ts_ms LIMIT 20"))
spark.sql("SELECT op, COUNT(*) as count FROM default.bronze_customers_cdc GROUP BY op").show()

# ─── CELL 6: SILVER Layer (Cleaned, Deduplicated, Latest State) ──────────────
# Silver = cleaned and deduplicated data
# Strategy: For each customer ID, keep only the LATEST event
# Handle DELETE by marking records as deleted (soft delete)

from pyspark.sql.window import Window
from pyspark.sql.functions import row_number, when

# Read the Bronze table
bronze_data = spark.read.table("default.bronze_customers_cdc")

# Deduplication: Keep only the latest event per customer ID
# Window function partitions by ID and orders by ts_ms descending
window_spec = Window.partitionBy("id").orderBy(col("ts_ms").desc())

silver_df = (
    bronze_data
    .withColumn("row_num", row_number().over(window_spec))
    .filter(col("row_num") == 1)                        # Keep only latest per ID
    .drop("row_num")
    .withColumn(                                         # Map operation codes
        "operation",
        when(col("op").isin("c", "r"), "INSERT")
        .when(col("op") == "u", "UPDATE")
        .when(col("op") == "d", "DELETE")
        .otherwise("UNKNOWN")
    )
    .withColumn(                                         # Soft delete flag
        "is_deleted",
        when(col("op") == "d", lit(True)).otherwise(lit(False))
    )
    .select(
        "id", "name", "email", "city",
        "operation", "is_deleted", "ts_ms",
        current_timestamp().alias("silver_processed_at")
    )
)

# Write Silver table (overwrite = full refresh for batch)
silver_df.write.format("delta").mode("overwrite").saveAsTable("default.silver_customers")

print("✅ Silver table created: default.silver_customers")

# ─── CELL 7: Verify Silver Table ─────────────────────────────────────────────
# Show the final clean data
print("=== Silver Table: Latest Customer State ===")
display(spark.sql("""
    SELECT id, name, email, city, operation, is_deleted, ts_ms
    FROM default.silver_customers
    WHERE is_deleted = false
    ORDER BY id
    LIMIT 20
"""))

# Show summary statistics
print("\n=== Silver Table Summary ===")
spark.sql("""
    SELECT
        operation,
        is_deleted,
        COUNT(*) as record_count
    FROM default.silver_customers
    GROUP BY operation, is_deleted
    ORDER BY operation
""").show()

# Total active customers
print("=== Active Customers Count ===")
spark.sql("SELECT COUNT(*) as active_customers FROM default.silver_customers WHERE is_deleted = false").show()

# ─── CELL 8: Summary & Architecture Recap ────────────────────────────────────
print("""
╔════════════════════════════════════════════════════════════════╗
║          FLOW 2: SPARK STRUCTURED STREAMING SUMMARY           ║
╠════════════════════════════════════════════════════════════════╣
║                                                                ║
║  DATA FLOW:                                                    ║
║  PostgreSQL → Debezium CDC → Kafka → Spark Streaming →        ║
║  Bronze (Delta) → Silver (Delta)                               ║
║                                                                ║
║  KEY FEATURES:                                                 ║
║  ✅ Kafka as data source (spark.readStream.format("kafka"))    ║
║  ✅ CDC event extraction with schema parsing                   ║
║  ✅ INSERT/UPDATE/DELETE handling via op field                  ║
║  ✅ Checkpointing for exactly-once processing                  ║
║  ✅ Bronze layer: raw CDC events (append-only)                 ║
║  ✅ Silver layer: deduplicated, latest state per record        ║
║  ✅ Delta Lake format for ACID transactions                    ║
║                                                                ║
╚════════════════════════════════════════════════════════════════╝
""")
