import asyncio
import os
import httpx
import yaml
from pydantic import BaseModel

CONSUL_URL = os.getenv("CONSUL_URL", "http://127.0.0.1:8500")
SERVICE_NAME = "fastapi-service"
SERVICE_PORT = int(os.getenv("PORT", "8000"))
PROFILE = os.getenv("PROFILE", "dev")
CHECK_HOST = os.getenv("CONSUL_CHECK_HOST", "host.docker.internal")


class ServiceConfig(BaseModel):
    message: str = "Hello from FastAPI"
    env: str = "dev"
    version: str = "1.0.0"


current_config = ServiceConfig()


async def load_config() -> None:
    """Load YAML config from Consul KV (config/fastapi-service,dev/data)."""
    global current_config
    key = f"config/{SERVICE_NAME},{PROFILE}/data"
    try:
        async with httpx.AsyncClient(timeout=5.0, trust_env=False) as client:
            resp = await client.get(f"{CONSUL_URL}/v1/kv/{key}", params={"raw": "true"})
            if resp.status_code == 200:
                svc = (yaml.safe_load(resp.text) or {}).get("service", {})
                current_config = ServiceConfig(**svc)
    except Exception as exc:
        print(f"[Config] Consul KV unavailable ({exc}); using default config")


async def watch_config() -> None:
    """Watch Consul KV for live updates (replaces Spring @RefreshScope)."""
    key = f"config/{SERVICE_NAME},{PROFILE}/data"
    index = "0"
    async with httpx.AsyncClient(timeout=65.0, trust_env=False) as client:
        while True:
            try:
                resp = await client.get(
                    f"{CONSUL_URL}/v1/kv/{key}",
                    params={"index": index, "wait": "55s"},
                )
                new_index = resp.headers.get("X-Consul-Index")
                if new_index and new_index != index:
                    index = new_index
                    await load_config()
            except asyncio.CancelledError:
                raise
            except Exception:
                await asyncio.sleep(5)
