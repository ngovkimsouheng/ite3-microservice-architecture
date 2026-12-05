"""
Customer response schemas for service-to-service communication
"""
from pydantic import BaseModel, Field
from typing import Optional, Union


class EmailValue(BaseModel):
    """Email value object"""
    value: str


class PhoneNumberValue(BaseModel):
    """Phone number value object"""
    value: str


class CustomerIdValue(BaseModel):
    """Customer ID value object"""
    value: str


class CustomerResponse(BaseModel):
    """Customer data from customer-service"""
    id: Union[str, CustomerIdValue]
    username: str
    familyName: Optional[str] = None
    givenName: Optional[str] = None
    email: Optional[Union[str, EmailValue]] = None
    phoneNumber: Optional[Union[str, PhoneNumberValue]] = None
    status: Optional[str] = None
    
    class Config:
        from_attributes = True
    
    def model_post_init(self, __context) -> None:
        """Extract values from value objects after initialization"""
        # Extract id if it's a dict
        if isinstance(self.id, dict):
            self.id = self.id.get('value', self.id)
        
        # Extract email if it's a dict
        if isinstance(self.email, dict):
            self.email = self.email.get('value', self.email)
        
        # Extract phoneNumber if it's a dict
        if isinstance(self.phoneNumber, dict):
            self.phoneNumber = self.phoneNumber.get('value', self.phoneNumber)


class CustomerListResponse(BaseModel):
    """List of customers"""
    customers: list[CustomerResponse]
    total: int
