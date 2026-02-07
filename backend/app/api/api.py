from fastapi import APIRouter
from app.api.endpoints import predict, chatbot, reports, community, api_auth

api_router = APIRouter()
api_router.include_router(predict.router, tags=["predict"])
api_router.include_router(chatbot.router, prefix="/chat", tags=["chat"])
api_router.include_router(reports.router, tags=["reports"])
api_router.include_router(community.router, prefix="/community", tags=["community"])
api_router.include_router(api_auth.router, prefix="/auth", tags=["auth_json"])
