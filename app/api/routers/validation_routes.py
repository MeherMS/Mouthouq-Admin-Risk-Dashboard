"""
Internal validation endpoints. Read-only.

Responses here include the scenario labels (the answer key). This router is
kept separate on purpose. Do not add it to the public dashboard pages or
expose it outside the team.
"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.lifecycle.models import WarningType
from app.lifecycle.validation_queries import scenario_validation

router = APIRouter(prefix="/validation", tags=["internal validation"])


class TypeCount(BaseModel):
    warning_type: WarningType
    fires: int
    deals: int
    problem_observed: int


class ScenarioRow(BaseModel):
    scenario: str
    mapped: bool
    deals: int
    share: float
    expected_warning: WarningType | None
    expected_hit_rate: float | None
    deals_any_warning: int
    any_warning_rate: float
    warnings: list[TypeCount]


@router.get("/scenarios", response_model=list[ScenarioRow])
def validation_scenarios(db: Session = Depends(get_db)):
    return scenario_validation(db)