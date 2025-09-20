from sqlalchemy.orm import Session
from models.chatbot.chatbot_model import Conversation, Order, Product
from typing import List, Optional

def save_conversation(db: Session, session_id: str, user_message: str, bot_response: str, tool_used: Optional[str] = None, tool_result: Optional[str] = None):
    """Save conversation to database"""
    conversation = Conversation(
        session_id=session_id,
        user_message=user_message,
        bot_response=bot_response,
        tool_used=tool_used,
        tool_result=tool_result
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return conversation

def get_conversation_history(db: Session, session_id: str, limit: int = 3) -> List[Conversation]:
    """Get recent conversation history for a session"""
    return db.query(Conversation).filter(
        Conversation.session_id == session_id
    ).order_by(Conversation.created_at.desc()).limit(limit).all()

def get_order_status(db: Session, order_number: str) -> Optional[Order]:
    """Get order status by order number"""
    return db.query(Order).filter(Order.order_number == order_number).first()

def get_product_info(db: Session, product_name: str) -> Optional[Product]:
    """Get product information by name"""
    return db.query(Product).filter(Product.name.ilike(f"%{product_name}%")).first()

def list_products(db: Session) -> List[Product]:
    """Return all products"""
    return db.query(Product).order_by(Product.name).all()

def create_sample_orders(db: Session):
    """Create sample orders for testing"""
    # Ensure sample products exist first
    products = db.query(Product).all()
    prod_map = {p.name: p for p in products}

    sample_data = [
        ("ORD001", "John Doe", "Shipped", "Laptop Pro X1"),
        ("ORD002", "Jane Smith", "Processing", "Smartphone Y2"),
        ("ORD003", "Bob Johnson", "Delivered", "Headphones Z3"),
    ]

    for order_number, customer, status, product_name in sample_data:
        existing = db.query(Order).filter(Order.order_number == order_number).first()
        if existing:
            continue

        product = prod_map.get(product_name) or db.query(Product).filter(Product.name == product_name).first()
        if not product:
            # skip if product missing
            continue

        order = Order(order_number=order_number, customer_name=customer, status=status, product_id=product.id)
        db.add(order)

    db.commit()

def create_sample_products(db: Session):
    """Create sample products for testing"""
    sample_products = [
        Product(
            name="Laptop Pro X1",
            description="High-performance laptop for professionals",
            features="Intel i7 processor, 16GB RAM, 512GB SSD, 14-inch display",
            warranty_period="2 years",
            warranty_process="Contact customer service with purchase receipt and product serial number"
        ),
        Product(
            name="Smartphone Y2",
            description="Latest smartphone with advanced camera",
            features="48MP camera, 128GB storage, 6.1-inch OLED display, 5G connectivity",
            warranty_period="1 year",
            warranty_process="Visit authorized service center or contact support online"
        ),
        Product(
            name="Headphones Z3",
            description="Noise-cancelling wireless headphones",
            features="Active noise cancellation, 30-hour battery, Bluetooth 5.0, premium sound quality",
            warranty_period="1 year",
            warranty_process="Register product online and contact support for warranty claims"
        ),
    ]
    
    for product in sample_products:
        existing = db.query(Product).filter(Product.name == product.name).first()
        if not existing:
            db.add(product)
    
    db.commit()

def create_order(db: Session, product_name: str, customer_name: str = "Guest") -> Order:
    """Create a new order record in the database."""
    import datetime
    import random

    # Create a semi-unique order number using timestamp + random suffix
    order_number = f"ORD{int(datetime.datetime.utcnow().timestamp())}{random.randint(100,999)}"

    # find product by name (case-insensitive)
    product = db.query(Product).filter(Product.name.ilike(f"%{product_name}%")).first()
    if not product:
        # create a basic product entry if it doesn't exist
        product = Product(
            name=product_name,
            description="",
            features="",
            warranty_period="",
            warranty_process=""
        )
        db.add(product)
        db.commit()
        db.refresh(product)

    order = Order(
        order_number=order_number,
        customer_name=customer_name,
        status="Processing",
        product_id=product.id
    )

    db.add(order)
    db.commit()
    db.refresh(order)
    return order

def get_orders_for_session(db: Session, session_id: str) -> List[Order]:
    """Return Order objects that were created during a given chat session.

    This inspects the conversations table for tool_used entries that_start_with 'create_order:'
    and extracts order numbers from the corresponding tool_result, then returns the Order rows.
    """
    from models.chatbot.chatbot_model import Conversation as Conv
    import re

    orders: List[Order] = []

    convs = db.query(Conv).filter(Conv.session_id == session_id, Conv.tool_used.ilike('create_order:%')).all()
    for c in convs:
        # try to find an ORD number in the tool_result
        if c.tool_result:
            m = re.search(r'(ORD\d+)', c.tool_result)
            if m:
                ord_num = m.group(1)
                o = db.query(Order).filter(Order.order_number == ord_num).first()
                if o:
                    orders.append(o)
                    continue
        # fallback: try to parse product name from tool_used and lookup most recent order for that product
        try:
            if c.tool_used and ':' in c.tool_used:
                _, prod = c.tool_used.split(':', 1)
                # join with Product to match by name
                o = db.query(Order).join(Product, Order.product_id == Product.id).filter(Product.name.ilike(f"%{prod}%"))
                o = o.order_by(Order.created_at.desc()).first()
                if o:
                    orders.append(o)
        except Exception:
            continue

    return orders
