import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.core.config import SERVICE_NAME, load_config, watch_config
from app.core.consul import deregister_service, register_service
from app.grpc.customer_client import close_customer_grpc_client
from app.routers.spring_ecosystem import router as spring_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    await load_config()                           # 1. Load Consul KV config
    watch_task = asyncio.create_task(watch_config())  # 2. Watch for live updates
    await register_service()                      # 3. Register in Consul
    # gRPC client will auto-connect on first use
    try:
        yield
    finally:
        watch_task.cancel()
        await deregister_service()                # 4. Deregister on shutdown
        close_customer_grpc_client()              # 5. Close gRPC connections


app = FastAPI(title=SERVICE_NAME, lifespan=lifespan)
app.include_router(spring_router)


@app.get("/actuator/health")
async def health():
    return {"status": "UP"}
