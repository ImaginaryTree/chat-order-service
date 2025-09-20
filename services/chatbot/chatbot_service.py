from sqlalchemy.orm import Session
from repo.chatbot.chatbot_repository import (
    save_conversation, get_conversation_history, 
    get_order_status, get_product_info
)
from core.chatbot.llm_pipeline import ChatbotPipeline
from models.chatbot.chatbot_dto import ChatMessage, ChatResponse
from typing import Optional

class ChatbotService:
    def __init__(self):
        self.pipeline = ChatbotPipeline()
    
    def process_chat_message(self, db: Session, chat_message: ChatMessage) -> ChatResponse:
        """Process a chat message and return response"""
        session_id = chat_message.session_id
        user_message = chat_message.message

        # Get conversation history
        history = get_conversation_history(db, session_id, limit=3)

        # Process message with LLM (pass db so pipeline can query products if needed)
        bot_response, tool_used = self.pipeline.process_message(user_message, history, db)

        # If user explicitly requests "list my orders" handle it deterministically using session_id
        lower_msg = user_message.lower()
        list_order_keywords = ["order apa saja", "list order", "daftar order", "semua order", "order saya", "pesanan saya"]
        if any(k in lower_msg for k in list_order_keywords):
            try:
                from repo.chatbot.chatbot_repository import get_orders_for_session
                orders = get_orders_for_session(db, session_id)
                if not orders:
                    bot_response = "Anda belum memiliki order yang tercatat pada sesi ini."
                    tool_used = None
                    tool_result = None
                    save_conversation(db, session_id, user_message, bot_response, tool_used, tool_result)
                    return ChatResponse(response=bot_response, tool_used=None, tool_result=None)

                # build concise order list
                lines = []
                for o in orders:
                    prod_name = o.product.name if getattr(o, 'product', None) else str(getattr(o, 'product_id', ''))
                    lines.append(f"- {o.order_number} | {prod_name} | {o.status}")
                bot_response = "Berikut daftar order Anda pada sesi ini:\n" + "\n".join(lines)
                tool_used = None
                tool_result = None
                save_conversation(db, session_id, user_message, bot_response, tool_used, tool_result)
                return ChatResponse(response=bot_response, tool_used=None, tool_result=None)
            except Exception:
                # fall back to LLM response
                pass

        # If user asks for list of available products, return products from DB (bypass LLM)
        list_product_keywords = ["list produk", "daftar produk", "produk yang tersedia", "produk tersedia", "berikan saya list produk", "tampilkan produk"]
        if any(k in lower_msg for k in list_product_keywords):
            try:
                from repo.chatbot.chatbot_repository import list_products
                products = list_products(db)
                if not products:
                    bot_response = "Saat ini belum ada produk yang tercatat di database."
                    tool_used = None
                    tool_result = None
                    save_conversation(db, session_id, user_message, bot_response, tool_used, tool_result)
                    return ChatResponse(response=bot_response, tool_used=None, tool_result=None)

                lines = []
                for p in products:
                    desc = p.description if p.description else "(no description)"
                    features = p.features if p.features else ""
                    lines.append(f"- {p.name}: {desc}{(' — Fitur: ' + features) if features else ''}")

                bot_response = "Berikut daftar produk yang tersedia:\n" + "\n".join(lines)
                tool_used = None
                tool_result = None
                save_conversation(db, session_id, user_message, bot_response, tool_used, tool_result)
                return ChatResponse(response=bot_response, tool_used=None, tool_result=None)
            except Exception:
                # fall back to LLM
                pass

        # Execute tool if needed
        tool_result = None
        if tool_used:
            tool_result = self._execute_tool(db, tool_used)
            # Enhance response with tool result
            if tool_result:
                bot_response = self._enhance_response_with_tool_result(bot_response, tool_used, tool_result)

        # Save conversation
        save_conversation(
            db, session_id, user_message, bot_response,
            tool_used, tool_result
        )

        return ChatResponse(
            response=bot_response,
            tool_used=tool_used,
            tool_result=tool_result
        )
    
    def _execute_tool(self, db: Session, tool_call: str) -> Optional[str]:
        """Execute tool call and return result"""
        try:
            tool_name, tool_param = tool_call.split(":", 1)
            
            if tool_name == "get_order_status":
                order = get_order_status(db, tool_param)
                if order:
                    product_name = order.product.name if getattr(order, 'product', None) else str(order.product_id)
                    return f"Order {order.order_number}: Status is '{order.status}' for product '{product_name}'"
                else:
                    return f"Order {tool_param} not found"
            
            elif tool_name == "get_product_info":
                product = get_product_info(db, tool_param)
                if product:
                    return f"Product: {product.name}\nDescription: {product.description}\nFeatures: {product.features}"
                else:
                    return f"Product '{tool_param}' not found"
            
            elif tool_name == "get_product_warranty":
                product = get_product_info(db, tool_param)
                if product:
                    return f"Warranty for {product.name}: {product.warranty_period}\nProcess: {product.warranty_process}"
                else:
                    return f"Product '{tool_param}' not found"

            elif tool_name == "create_order":
                # tool_param is expected to be the product name
                from repo.chatbot.chatbot_repository import create_order
                order = create_order(db, tool_param)
                if order:
                    prod_name = order.product.name if getattr(order, 'product', None) else str(getattr(order, 'product_id', ''))
                    return f"Created order {order.order_number} for product '{prod_name}'. Current status: {order.status}"
                else:
                    return f"Failed to create order for '{tool_param}'"
            
            return None
            
        except Exception as e:
            return f"Error executing tool: {str(e)}"
    
    def _enhance_response_with_tool_result(self, original_response: str, tool_used: str, tool_result: str) -> str:
        """Enhance the LLM response with tool results"""
        tool_name = tool_used.split(":")[0]
        
        if tool_name == "get_order_status":
            if "not found" in tool_result.lower():
                # Return a concise, action-oriented message (override LLM prompt)
                return "Saya tidak menemukan order dengan nomor tersebut. Apakah Anda ingin membuat pesanan baru atau memberikan nomor order yang benar?"
            else:
                return f"Here's your order information:\n{tool_result}\n\nIs there anything else I can help you with regarding your order?"
        
        elif tool_name == "get_product_info":
            if "not found" in tool_result.lower():
                return f"I couldn't find information about that specific product. {original_response}"
            else:
                return f"Here's the information about the product:\n\n{tool_result}\n\nWould you like to know anything else about this product?"
        
        elif tool_name == "get_product_warranty":
            if "not found" in tool_result.lower():
                return f"I couldn't find warranty information for that product. {original_response}"
            else:
                return f"Here's the warranty information:\n\n{tool_result}\n\nDo you need help with anything else regarding the warranty process?"
        elif tool_name == "create_order":
            # For create_order prefer the tool_result confirmation as the main message
            if "created order" in tool_result.lower():
                return f"{tool_result}\n\nTerima kasih, pesanan Anda sedang diproses. Apakah ada yang bisa saya bantu lagi?"
            else:
                return f"{original_response}\n\n{tool_result}"

        return f"{original_response}\n\nAdditional info: {tool_result}"
    
    def get_session_history(self, db: Session, session_id: str):
        """Get conversation history for a session"""
        return get_conversation_history(db, session_id, limit=10)
