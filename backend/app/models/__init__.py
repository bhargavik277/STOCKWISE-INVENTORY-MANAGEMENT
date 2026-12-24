"""SQLAlchemy models.

Import each new model in this file so Alembic can detect it for migrations.
"""

from app.models.category import Category
from app.models.product import Product
from app.models.stock_movement import MovementType, StockMovement
from app.models.supplier import Supplier
from app.models.user import User, UserRole

__all__ = [
    "Category",
    "MovementType",
    "Product",
    "StockMovement",
    "Supplier",
    "User",
    "UserRole",
]
