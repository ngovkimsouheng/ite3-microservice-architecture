from fastapi import APIRouter, HTTPException
from app.core import config
from app.core.consul import INSTANCE_ID, discover_service

router = APIRouter(prefix="/api/spring", tags=["Spring Eco-System"])


@router.get("/info")
async def instance_info():
    """Shows which port/instance handled the request (for load-balance demo)."""
    return {
        "service": config.SERVICE_NAME,
        "instance_id": INSTANCE_ID,
        "port": config.SERVICE_PORT,
    }


@router.get("/consul/config")
async def get_consul_config():
    """Return live config loaded from Consul KV."""
    return config.current_config


@router.get("/discover/{service_name}")
async def resolve_service(service_name: str):
    """Return a load-balanced URL for a service registered in Consul."""
    try:
        return {"service": service_name, "url": await discover_service(service_name)}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
