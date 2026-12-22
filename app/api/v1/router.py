from fastapi import APIRouter

from app.api.v1.endpoints import admin, ai, auth, chat, locations, media, reports

api_router = APIRouter()

api_router.include_router(auth.router)
api_router.include_router(chat.router)
# Register locations BEFORE reports so /reports/check-duplicates and /reports/map win over /reports/{report_id}
api_router.include_router(locations.router)
api_router.include_router(reports.router)
api_router.include_router(media.router)
api_router.include_router(ai.router)
api_router.include_router(admin.router)
