"""
Warning endpoints (Step 4). Read-only.

Protected by the global API key in main.py, like every other route.
Responses never include synthetic_scenario or other generator fields.
"""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.schemas import Page
from app.lifecycle.models import WarningType
from app.lifecycle.warning_queries import get_warning, list_warnings, warning_summary

router = APIRouter(prefix="/warnings", tags=["warnings"])


class WarningSummaryRow(BaseModel):
    warning_type: WarningType
    outcome_label: str
    fires: int
    problem_observed: int
    precision: float | None
    caught_early: int
    median_lead_hours: float | None
    actor_response: str


class WarningListItem(BaseModel):
    id: int
    deal_id: int
    warning_type: WarningType
    outcome_label: str
    recipient: str
    issued_at_utc: datetime
    reason: str
    problem_observed: bool
    problem_at_utc: datetime | None
    lead_hours: float | None
    actor_response: str


class WarningDeal(BaseModel):
    id: int
    customer_id: int
    store_id: int
    amount_sar: float
    created_at_utc: datetime
    promised_delivery_at_utc: datetime | None
    closed_at_utc: datetime | None


class WarningDetail(WarningListItem):
    deal: WarningDeal


# Declared before /{warning_id} so "summary" is not parsed as an id.
@router.get("/summary", response_model=list[WarningSummaryRow])
def warnings_summary(db: Session = Depends(get_db)):
    return warning_summary(db)


@router.get("", response_model=Page[WarningListItem])
def warnings_list(
    warning_type: WarningType | None = None,
    problem_observed: bool | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    items, total = list_warnings(db, warning_type, problem_observed, limit, offset)
    return Page[WarningListItem](items=items, total=total, limit=limit, offset=offset)


@router.get("/{warning_id}", response_model=WarningDetail)
def warning_detail(warning_id: int, db: Session = Depends(get_db)):
    row = get_warning(db, warning_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Warning not found")
    return row