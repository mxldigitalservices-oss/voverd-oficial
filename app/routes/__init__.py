from fastapi import APIRouter

from app.routes import (
    admin_routes,
    analytics_routes,
    auth_routes,
    comment_routes,
    media_routes,
    note_routes,
    public_routes,
)

api_router = APIRouter()
api_router.include_router(auth_routes.router)
api_router.include_router(admin_routes.router)
api_router.include_router(note_routes.router)
api_router.include_router(media_routes.router)
api_router.include_router(comment_routes.router)
api_router.include_router(analytics_routes.router)
api_router.include_router(public_routes.router)
