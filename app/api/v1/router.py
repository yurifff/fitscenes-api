from fastapi import APIRouter

from app.api.v1.scenes import router as scenes_router

router = APIRouter()
router.include_router(scenes_router)
