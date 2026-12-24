from fastapi import APIRouter

from app.api.v1.endpoints import (
    auth,
    categories,
    dashboard,
    health,
    products,
    stock,
    suppliers,
    users,
)

api_router = APIRouter()

# Add new endpoint routers here as each module is built.
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(categories.router)
api_router.include_router(products.router)
api_router.include_router(suppliers.router)
api_router.include_router(stock.router)
api_router.include_router(dashboard.router)
api_router.include_router(users.router)
