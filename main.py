from fastapi import FastAPI, Depends
from api.controllers.user import user_controller
from api.controllers.chatbot import chatbot_controller
from repo.db import get_db, engine, Base
from repo.chatbot.chatbot_repository import create_sample_orders, create_sample_products
from sqlalchemy.orm import Session

# Create database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Chatbot API", description="A simple chatbot with conversation memory")

app.include_router(user_controller.router, include_in_schema=False)
app.include_router(chatbot_controller.router)

@app.on_event("startup")
def startup_event():
    """Initialize sample data on startup"""
    db = next(get_db())
    try:
        # create products first so sample orders can reference them
        create_sample_products(db)
        create_sample_orders(db)
    finally:
        db.close()

@app.get("/", include_in_schema=False)
def read_root():
    return {"message": "Chatbot API is running"}

@app.get("/health", include_in_schema=False)
def health_check():
    return {"status": "healthy"}
