from fastapi import APIRouter

from app.api.auth import router as auth_router
from app.api.cart import router as cart_router
from app.api.catalogue import router as catalogue_router
from app.api.chat import router as chat_router
from app.api.eval import router as eval_router
from app.api.health import router as health_router
from app.api.orders import router as orders_router
from app.api.profiles import router as profiles_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(eval_router)
api_router.include_router(profiles_router)
api_router.include_router(catalogue_router)
api_router.include_router(cart_router)
api_router.include_router(chat_router)
api_router.include_router(orders_router)
