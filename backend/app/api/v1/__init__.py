from fastapi import APIRouter

from app.api.v1 import ai, auth, compare, goals, health, me, profiles, reports, repos

router = APIRouter()
router.include_router(health.router)
router.include_router(auth.router)
router.include_router(profiles.router)
router.include_router(repos.router)
router.include_router(compare.router)
router.include_router(me.router)
router.include_router(goals.router)
router.include_router(ai.router)
router.include_router(reports.router)
