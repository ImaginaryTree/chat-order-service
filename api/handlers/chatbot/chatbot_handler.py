from fastapi import Depends
from sqlalchemy.orm import Session
from repo.db import get_db
from models.chatbot.chatbot_dto import ChatMessage, ChatResponse
from services.chatbot.chatbot_service import ChatbotService

def handle_chat_message(chat_message: ChatMessage, db: Session = Depends(get_db)) -> ChatResponse:
    """Handle chat message request"""
    chatbot_service = ChatbotService()
    return chatbot_service.process_chat_message(db, chat_message)

def handle_get_history(session_id: str, db: Session = Depends(get_db)):
    """Handle get conversation history request"""
    chatbot_service = ChatbotService()
    return chatbot_service.get_session_history(db, session_id)
