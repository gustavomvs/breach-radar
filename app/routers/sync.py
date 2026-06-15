import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..hibp_client import FeedUnavailableError
from ..schemas import SyncResult
from ..sync_service import run_sync

logger = logging.getLogger("breach_radar.sync")

router = APIRouter(tags=["sync"])


@router.post("/sync", response_model=SyncResult)
def trigger_sync(db: Session = Depends(get_db)) -> SyncResult:
    try:
        result = run_sync(db)
    except FeedUnavailableError as exc:
        logger.warning("sync abortado: feed indisponivel (%s)", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Feed da HIBP indisponivel: {exc}",
        ) from exc

    if result["status"] == "not_modified":
        logger.info("sync ignorado: feed sem alteracoes (304)")
    else:
        logger.info(
            "sync concluido",
            extra={"synced_count": result["synced"], "created_count": result["created"]},
        )
    return SyncResult(**result)
