from fastapi import APIRouter
from app.schemas.responses import StatusResponse

router = APIRouter()


@router.get("/health", response_model=StatusResponse, tags=["health"])
def health_check() -> StatusResponse:
    return StatusResponse(status="ok")
