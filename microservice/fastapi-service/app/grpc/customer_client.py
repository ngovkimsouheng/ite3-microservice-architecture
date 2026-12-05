"""
gRPC client for Customer Service
"""
import os
from typing import Optional

# Try to import grpc, but make it optional
try:
    import grpc
    from app.grpc.generated import customer_pb2, customer_pb2_grpc
    GRPC_AVAILABLE = True
except ImportError as e:
    print(f"[WARNING] gRPC not available: {e}")
    print("[WARNING] gRPC endpoints will return 503 Service Unavailable")
    GRPC_AVAILABLE = False
    grpc = None
    customer_pb2 = None
    customer_pb2_grpc = None


class CustomerGrpcClient:
    """Client to call Customer Service via gRPC"""
    
    def __init__(self, host: str = None, port: int = None):
        """
        Initialize the gRPC client.
        
        Args:
            host: Customer service host (default: localhost)
            port: Customer service gRPC port (default: 9090)
        """
        if not GRPC_AVAILABLE:
            raise RuntimeError("gRPC is not available due to system policy restrictions")
            
        self.host = host or os.getenv("CUSTOMER_GRPC_HOST", "localhost")
        self.port = port or int(os.getenv("CUSTOMER_GRPC_PORT", "9090"))
        self.address = f"{self.host}:{self.port}"
        self._channel: Optional[grpc.Channel] = None
        self._stub: Optional[customer_pb2_grpc.CustomerGrpcServiceStub] = None
    
    def connect(self):
        """Establish gRPC channel connection"""
        if not GRPC_AVAILABLE:
            raise RuntimeError("gRPC is not available")
            
        if self._channel is None:
            self._channel = grpc.insecure_channel(self.address)
            self._stub = customer_pb2_grpc.CustomerGrpcServiceStub(self._channel)
            print(f"[gRPC] Connected to customer-service at {self.address}")
    
    def close(self):
        """Close the gRPC channel"""
        if self._channel:
            self._channel.close()
            self._channel = None
            self._stub = None
            print(f"[gRPC] Disconnected from customer-service")
    
    def get_customer_by_id(self, customer_id: str) -> dict:
        """
        Call GetCustomerById RPC method.
        
        Args:
            customer_id: UUID of the customer
            
        Returns:
            dict with customer data: {"id": str, "name": str, "email": str}
            
        Raises:
            grpc.RpcError: If the RPC call fails
        """
        if not GRPC_AVAILABLE:
            raise RuntimeError("gRPC is not available")
            
        if not self._stub:
            self.connect()
        
        try:
            request = customer_pb2.CustomerRequest(id=customer_id)
            response = self._stub.GetCustomerById(request, timeout=5.0)
            
            return {
                "id": response.id,
                "name": response.name,
                "email": response.email,
            }
        except grpc.RpcError as e:
            error_code = e.code()
            error_details = e.details()
            print(f"[gRPC Error] Code: {error_code}, Details: {error_details}")
            raise
    
    def __enter__(self):
        """Context manager entry"""
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        self.close()


# Global client instance (singleton pattern for connection pooling)
_customer_client: Optional[CustomerGrpcClient] = None


def get_customer_grpc_client() -> CustomerGrpcClient:
    """
    Get or create the global CustomerGrpcClient instance.
    
    Returns:
        CustomerGrpcClient: The singleton client instance
        
    Raises:
        RuntimeError: If gRPC is not available
    """
    if not GRPC_AVAILABLE:
        raise RuntimeError("gRPC is not available due to system policy restrictions")
        
    global _customer_client
    if _customer_client is None:
        _customer_client = CustomerGrpcClient()
        _customer_client.connect()
    return _customer_client


def close_customer_grpc_client():
    """Close the global gRPC client connection"""
    global _customer_client
    if _customer_client:
        _customer_client.close()
        _customer_client = None
