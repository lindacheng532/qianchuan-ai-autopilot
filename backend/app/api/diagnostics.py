from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.diagnostics.alert_diagnosis import diagnose_alert

router = APIRouter(prefix="/diagnostics", tags=["diagnostics"])


@router.get("/alerts/{alert_id}")
def get_alert_diagnosis(alert_id: int, db: Session = Depends(get_db)):
    """Generate a deterministic, read-only diagnosis for an existing alert."""
    result = diagnose_alert(db, alert_id)
    if result is None:
        raise HTTPException(status_code=404, detail="告警不存在")
    return result
