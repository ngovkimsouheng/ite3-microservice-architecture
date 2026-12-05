"""
Validation Script: Query Apache Iceberg table on RustFS REST Catalog
Usage:
    pip install "pyiceberg[s3fs,pyarrow]"
    python validate_iceberg_lakehouse.py
"""

from pyiceberg.catalog import load_catalog

def main():
    print("=" * 60)
    print("CONNECTING TO RUSTFS APACHE ICEBERG REST CATALOG")
    print("=" * 60)

    # Initialize REST catalog pointing to RustFS
    catalog = load_catalog(
        "rustfs_iceberg",
        **{
            "type": "rest",
            "uri": "http://localhost:9000/iceberg",
            "warehouse": "warehouse",
            "s3.endpoint": "http://localhost:9000",
            "s3.access-key-id": "admin",
            "s3.secret-access-key": "admin123",
            "s3.path-style-access": "true",
            "s3.region": "us-east-1"
        }
    )

    print("\n1. Listing Namespaces:")
    namespaces = catalog.list_namespaces()
    print("   Namespaces found:", namespaces)

    print("\n2. Listing Tables in 'default':")
    tables = catalog.list_tables("default")
    print("   Tables found:", tables)

    print("\n3. Loading Table 'default.customers':")
    table = catalog.load_table("default.customers")
    print("   Table Schema:")
    for field in table.schema().fields:
        print(f"     - {field.name}: {field.field_type}")

    print("\n4. Table Metadata:")
    print(f"   Current Snapshot ID: {table.current_snapshot().snapshot_id if table.current_snapshot() else 'None'}")
    print(f"   Location: {table.location()}")

    print("\n5. Querying Current Table Records (Arrow / Pandas):")
    df = table.scan().to_pandas()
    print(f"   Total rows in Iceberg table: {len(df)}")
    print(df.head(20))

    print("\n6. Inspecting Snapshots & Operation History:")
    for snapshot in table.snapshots():
        print(f"   Snapshot ID: {snapshot.snapshot_id}, Operation: {snapshot.summary.get('operation')}, "
              f"Timestamp: {snapshot.timestamp_ms}")

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"Error connecting or reading Iceberg table: {e}")
        print("\nTip: Ensure ite-rustfs is running on localhost:9000 and data has been ingested.")
