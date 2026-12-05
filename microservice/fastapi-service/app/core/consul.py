import uuid
import httpx
from app.core.config import CHECK_HOST, CONSUL_URL, SERVICE_NAME, SERVICE_PORT

INSTANCE_ID = f"{SERVICE_NAME}-{uuid.uuid4().hex[:6]}"
_rr_index = 0


async def register_service() -> None:
    """Register this FastAPI instance and health check in Consul."""
    payload = {
        "ID": INSTANCE_ID,
        "Name": SERVICE_NAME,
        "Address": "127.0.0.1",
        "Port": SERVICE_PORT,
        "Check": {
            "HTTP": f"http://{CHECK_HOST}:{SERVICE_PORT}/actuator/health",
            "Interval": "10s",
            "DeregisterCriticalServiceAfter": "10s",
        },
    }
    try:
        async with httpx.AsyncClient(timeout=5.0, trust_env=False) as client:
            resp = await client.put(f"{CONSUL_URL}/v1/agent/service/register", json=payload)
            resp.raise_for_status()
        print(f"[Consul] Registered {INSTANCE_ID} on port {SERVICE_PORT}")
    except Exception as exc:
        print(f"[Consul] Register failed ({exc}); continuing locally")


async def deregister_service() -> None:
    """Remove this FastAPI instance from Consul on shutdown."""
    try:
        async with httpx.AsyncClient(timeout=5.0, trust_env=False) as client:
            await client.put(f"{CONSUL_URL}/v1/agent/service/deregister/{INSTANCE_ID}")
    except Exception:
        pass


async def discover_service(service_name: str) -> str:
    """Discover healthy instances from Consul and pick one via round-robin."""
    global _rr_index
    async with httpx.AsyncClient(timeout=5.0, trust_env=False) as client:
        resp = await client.get(
            f"{CONSUL_URL}/v1/health/service/{service_name}",
            params={"passing": "true"},
        )
        resp.raise_for_status()
        instances = resp.json()

    if not instances:
        raise RuntimeError(f"No healthy instances for '{service_name}'")

    chosen = instances[_rr_index % len(instances)]["Service"]
    _rr_index += 1
    return f"http://{chosen['Address']}:{chosen['Port']}"
