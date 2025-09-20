#!/usr/bin/env python3
"""
Initialize sample data for the chatbot
"""
import sys
import os

# Add project root to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from repo.db import SessionLocal
from repo.chatbot.chatbot_repository import create_sample_orders, create_sample_products

def init_sample_data():
    """Initialize sample data"""
    db = SessionLocal()
    try:
        print("Creating sample orders...")
        create_sample_orders(db)
        print("Sample orders created!")
        
        print("Creating sample products...")
        create_sample_products(db)
        print("Sample products created!")
        
        print("Sample data initialization complete!")
    except Exception as e:
        print(f"Error initializing sample data: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    init_sample_data()
