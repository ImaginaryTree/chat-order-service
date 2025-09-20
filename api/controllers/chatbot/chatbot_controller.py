from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from api.handlers.chatbot.chatbot_handler import handle_chat_message, handle_get_history
from models.chatbot.chatbot_dto import ChatMessage, ChatResponse, ConversationHistory
from repo.db import get_db
from typing import List

router = APIRouter(prefix="/chatbot", tags=["chatbot"])

@router.post("/chat", response_model=ChatResponse)
def chat(chat_message: ChatMessage, db: Session = Depends(get_db)):
    """Chat with the bot"""
    return handle_chat_message(chat_message, db)

@router.get("/history/{session_id}", response_model=List[ConversationHistory])
def get_conversation_history(session_id: str, db: Session = Depends(get_db)):
    """Get conversation history for a session"""
    return handle_get_history(session_id, db)
