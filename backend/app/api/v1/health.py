from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health", summary="Service health")
def health_check() -> dict[str, str]:
    """Lightweight liveness endpoint; dependency readiness is added with DB/Redis."""
    return {"status": "ok", "service": "meetingiq-api"}
