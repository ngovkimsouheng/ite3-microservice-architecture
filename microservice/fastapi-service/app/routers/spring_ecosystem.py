from fastapi import APIRouter, HTTPException
import httpx
from app.core import config
from app.core.consul import INSTANCE_ID, discover_service
from app.clients.customer_client import get_customer_http_client
from app.schemas.customer import CustomerResponse

# Try to import gRPC client, but make it optional
try:
    from app.grpc.customer_client import get_customer_grpc_client, GRPC_AVAILABLE
    import grpc
except ImportError:
    GRPC_AVAILABLE = False
    get_customer_grpc_client = None
    grpc = None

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


@router.get("/grpc/customers/{customer_id}")
async def get_customer_via_grpc(customer_id: str):
    """
    Call customer-service via gRPC to retrieve customer details.
    
    Args:
        customer_id: UUID of the customer
        
    Returns:
        Customer data: {"id": str, "name": str, "email": str}
    """
    if not GRPC_AVAILABLE:
        raise HTTPException(
            status_code=503, 
            detail="gRPC is not available due to system Application Control policy restrictions. "
                   "The gRPC Python library cannot load required DLLs on this system."
        )
    
    try:
        client = get_customer_grpc_client()
        customer = client.get_customer_by_id(customer_id)
        return {
            "source": "gRPC",
            "customer": customer,
            "grpc_server": f"{client.host}:{client.port}"
        }
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except grpc.RpcError as e:
        error_code = e.code()
        error_details = e.details()
        
        # Map gRPC status codes to HTTP status codes
        if error_code == grpc.StatusCode.INVALID_ARGUMENT:
            raise HTTPException(status_code=400, detail=f"Invalid customer ID: {error_details}")
        elif error_code == grpc.StatusCode.NOT_FOUND:
            raise HTTPException(status_code=404, detail=f"Customer not found: {error_details}")
        elif error_code == grpc.StatusCode.UNAVAILABLE:
            raise HTTPException(status_code=503, detail=f"Customer service unavailable: {error_details}")
        else:
            raise HTTPException(status_code=500, detail=f"gRPC error ({error_code}): {error_details}")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Unexpected error: {str(exc)}") from exc



@router.get("/http/customers")
async def get_all_customers_via_http():
    """
    Get all customers from customer-service via HTTP REST API
    
    This demonstrates FastAPI calling Spring Boot service using HTTP
    """
    try:
        client = get_customer_http_client()
        customers = await client.get_all_customers()
        return customers
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 401:
            raise HTTPException(status_code=401, detail="Unauthorized - customer-service requires authentication")
        elif e.response.status_code == 404:
            raise HTTPException(status_code=404, detail="Customer service not found")
        else:
            raise HTTPException(status_code=e.response.status_code, detail=f"Customer service error: {e.response.text}")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Unexpected error: {str(exc)}") from exc


@router.get("/http/customers/{customer_id}")
async def get_customer_by_id_via_http(customer_id: str):
    """
    Get a specific customer by ID from customer-service via HTTP REST API
    
    Args:
        customer_id: Customer UUID
        
    Returns:
        Customer details
        
    This demonstrates microservice-to-microservice communication using HTTP
    """
    try:
        client = get_customer_http_client()
        customer = await client.get_customer_by_id(customer_id)
        return customer
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 401:
            raise HTTPException(status_code=401, detail="Unauthorized - customer-service requires authentication")
        elif e.response.status_code == 404:
            raise HTTPException(status_code=404, detail=f"Customer {customer_id} not found")
        else:
            raise HTTPException(status_code=e.response.status_code, detail=f"Customer service error: {e.response.text}")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Unexpected error: {str(exc)}") from exc
