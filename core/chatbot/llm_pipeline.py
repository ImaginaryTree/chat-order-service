import os
import requests
import json
from typing import List, Dict, Any, Optional
from dotenv import load_dotenv
from models.chatbot.chatbot_model import Conversation

# Load environment variables from .env if present
load_dotenv()

class OllamaLLM:
    def __init__(self, model_name: Optional[str] = None, base_url: Optional[str] = None):
        # Read settings from environment with sensible defaults
        self.base_url = base_url or os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        self.model_name = model_name or os.getenv("OLLAMA_MODEL", "llama3.2:3b")
    
    def generate_response(self, prompt: str) -> str:
        """Generate response using Ollama API"""
        try:
            response = requests.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": self.model_name,
                    "prompt": prompt,
                    "stream": False
                },
                timeout=30
            )
            
            if response.status_code == 200:
                return response.json().get("response", "Sorry, I couldn't generate a response.")
            else:
                return "Sorry, I'm having trouble connecting to the AI service."
        except Exception as e:
            return f"Error: {str(e)}"

class ChatbotPipeline:
    def __init__(self):
        self.llm = OllamaLLM()
        self.system_prompt = """You are a helpful customer service chatbot. You can help with:
1. Order status inquiries - ask for order number
2. Product information - provide details about product features
3. Warranty claims - explain the warranty process

Keep responses helpful, concise, and friendly. If you need specific information like order numbers or product names, ask the user to provide them.

If the user asks about orders, respond with: "I can help you check your order status. Please provide your order number."
If the user asks about products, respond with: "I can provide information about our products. Which product would you like to know about?"
If the user asks about warranty, respond with: "I can help you with warranty claims. Which product do you need warranty information for?"

Current conversation context:
"""

    def build_context(self, conversation_history: List[Conversation], current_message: str) -> str:
        """Build context from conversation history"""
        context = self.system_prompt
        
        # Add recent conversation history
        if conversation_history:
            context += "\nRecent conversation:\n"
            for conv in reversed(conversation_history):  # Reverse to show chronological order
                context += f"User: {conv.user_message}\n"
                context += f"Assistant: {conv.bot_response}\n"
        
        context += f"\nCurrent user message: {current_message}\n"
        context += "Assistant:"
        
        return context
    
    def extract_intent_and_entities(self, message: str) -> Dict[str, Any]:
        """Simple intent and entity extraction.

        Rules (simple heuristics):
        - If message contains explicit order id like ORD\d+ or a numeric id => order_status
        - If message includes purchase keywords (beli/pesan/...), and a known product name => create_order
        - Else check for order status keywords, product info keywords, or warranty keywords
        """
        import re

        message_lower = message.lower()
        intent = "general"
        entities: Dict[str, Any] = {}

        words = message.split()

        # 1) explicit order id (highest priority)
        for word in words:
            w = word.upper().strip()
            if re.match(r'^ORD\d+$', w) or w.isdigit():
                return {"intent": "order_status", "entities": {"order_number": w}}

        # product candidates to match against user text
        products = ["laptop pro x1", "smartphone y2", "headphones z3", "laptop", "smartphone", "headphones"]

        # 2) create order intent
        purchase_keywords = ["beli", "pesan", "ingin membeli", "order baru", "saya mau beli", "ingin order", "mau order", "order satu", "order"]
        if any(k in message_lower for k in purchase_keywords):
            for product in products:
                if product in message_lower:
                    return {"intent": "create_order", "entities": {"product_name": product}}

        # 3) order status (fallback without explicit id)
        if any(k in message_lower for k in ["pesanan", "status", "tracking", "dimana"]):
            return {"intent": "order_status", "entities": {}}

        # 4) product info
        if any(k in message_lower for k in ["produk", "product", "kelebihan", "fitur", "feature", "info"]):
            for product in products:
                if product in message_lower:
                    return {"intent": "product_info", "entities": {"product_name": product}}
            return {"intent": "product_info", "entities": {}}

        # 5) warranty
        if any(k in message_lower for k in ["garansi", "warranty", "claim", "klaim"]):
            for product in products:
                if product in message_lower:
                    return {"intent": "warranty", "entities": {"product_name": product}}
            return {"intent": "warranty", "entities": {}}

        return {"intent": intent, "entities": entities}
    
    def process_message(self, message: str, conversation_history: List[Conversation], db=None) -> tuple[str, Optional[str]]:
        """Process user message and return response with potential tool call"""
        # Extract intent and entities
        analysis = self.extract_intent_and_entities(message)
        intent = analysis["intent"]
        entities = analysis["entities"]
        
        tool_used = None
        
        # Determine if we need to call a tool
        if intent == "create_order" and "product_name" in entities:
            tool_used = f"create_order:{entities['product_name']}"
        elif intent == "order_status" and "order_number" in entities:
            tool_used = f"get_order_status:{entities['order_number']}"
        elif intent == "product_info" and "product_name" in entities:
            tool_used = f"get_product_info:{entities['product_name']}"
        elif intent == "warranty" and "product_name" in entities:
            tool_used = f"get_product_warranty:{entities['product_name']}"
        
        # If db is provided and intent relates to products, include known products in the context
        product_list_text = ""
        if db is not None and intent in ("product_info", "create_order", "warranty"):
            try:
                from repo.chatbot.chatbot_repository import list_products
                products = list_products(db)
                if products:
                    product_list_text = "\nAvailable products:\n"
                    for p in products:
                        product_list_text += f"- {p.name}: {p.description} (features: {p.features})\n"
            except Exception:
                # ignore DB errors — fall back to generic context
                product_list_text = ""

        # Build context and generate response
        context = self.build_context(conversation_history, message) + product_list_text
        response = self.llm.generate_response(context)
        
        return response, tool_used
