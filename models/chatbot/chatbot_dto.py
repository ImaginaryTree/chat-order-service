from pydantic import BaseModel
from typing import Optional
from datetime import datetime

class ChatMessage(BaseModel):
    session_id: str
    message: str

class ChatResponse(BaseModel):
    response: str
    tool_used: Optional[str] = None
    tool_result: Optional[str] = None

class ConversationHistory(BaseModel):
    id: int
    session_id: str
    user_message: str
    bot_response: str
    tool_used: Optional[str] = None
    tool_result: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

class OrderStatus(BaseModel):
    order_number: str
    customer_name: str
    status: str
    product: str

class ProductInfo(BaseModel):
    name: str
    description: str
    features: str
    warranty_period: str
    warranty_process: str
