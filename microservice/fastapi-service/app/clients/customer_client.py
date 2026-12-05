"""
HTTP Client for Customer Service
Uses httpx AsyncClient to call Spring Boot customer-service REST API
"""
import httpx
from typing import List, Optional, Dict
from app.core.consul import discover_service


class CustomerHttpClient:
    """
    Async HTTP client to call customer-service REST API
    """
    
    def __init__(self, timeout: float = 10.0):
        self.timeout = timeout
        self._base_url: Optional[str] = None
    
    async def _get_base_url(self) -> str:
        """Get customer-service URL from Consul (cached)"""
        if not self._base_url:
            self._base_url = await discover_service("customer-service")
        return self._base_url
    
    async def get_all_customers(self, token: Optional[str] = None) -> List[dict]:
        """
        Get all customers from customer-service
        
        Args:
            token: Optional OAuth2 Bearer token
            
        Returns:
            List of customer dictionaries
        """
        base_url = await self._get_base_url()
        
        headers = {}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.get(
                f"{base_url}/api/customers",
                headers=headers
            )
            response.raise_for_status()
            
            # Parse and flatten response
            data = response.json()
            return [self._flatten_customer(customer) for customer in data]
    
    async def get_customer_by_id(
        self, 
        customer_id: str, 
        token: Optional[str] = None
    ) -> dict:
        """
        Get a specific customer by ID
        
        Args:
            customer_id: Customer UUID
            token: Optional OAuth2 Bearer token
            
        Returns:
            Customer dictionary
            
        Raises:
            httpx.HTTPStatusError: If request fails
        """
        base_url = await self._get_base_url()
        
        headers = {}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.get(
                f"{base_url}/api/customers/{customer_id}",
                headers=headers
            )
            response.raise_for_status()
            
            # Parse and flatten response
            data = response.json()
            return self._flatten_customer(data)
    
    @staticmethod
    def _flatten_customer(customer: dict) -> dict:
        """
        Flatten nested value objects to simple strings
        
        Spring returns: {"id": {"value": "uuid"}, "email": {"value": "email"}}
        We want: {"id": "uuid", "email": "email"}
        """
        flattened = {}
        for key, value in customer.items():
            if isinstance(value, dict) and 'value' in value:
                flattened[key] = value['value']
            else:
                flattened[key] = value
        return flattened


# Global client instance
_customer_http_client: Optional[CustomerHttpClient] = None


def get_customer_http_client() -> CustomerHttpClient:
    """Get or create the global CustomerHttpClient instance"""
    global _customer_http_client
    if _customer_http_client is None:
        _customer_http_client = CustomerHttpClient()
    return _customer_http_client
