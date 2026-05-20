"""CRUD for admin-defined intents (used by the LLM intent classifier)."""

from __future__ import annotations

from datetime import datetime
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.deps import get_db, require_admin
from models.intent import Intent
from models.user import User
from schemas.intent import IntentCreate, IntentOut, IntentUpdate

router = APIRouter()


@router.get("", response_model=List[IntentOut])
def list_intents(
    db: Session = Depends(get_db), _admin: User = Depends(require_admin)
) -> List[IntentOut]:
    return [IntentOut.model_validate(i) for i in db.query(Intent).order_by(Intent.name).all()]


@router.post("", response_model=IntentOut, status_code=201)
def create_intent(
    payload: IntentCreate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> IntentOut:
    if db.query(Intent).filter(Intent.name == payload.name).first():
        raise HTTPException(status_code=409, detail="Intent name already exists.")
    intent = Intent(
        name=payload.name,
        description=payload.description,
        training_examples=payload.training_examples,
        response_template=payload.response_template,
    )
    db.add(intent)
    db.commit()
    db.refresh(intent)
    return IntentOut.model_validate(intent)


@router.put("/{intent_id}", response_model=IntentOut)
def update_intent(
    intent_id: int,
    payload: IntentUpdate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> IntentOut:
    intent = db.query(Intent).filter(Intent.id == intent_id).first()
    if intent is None:
        raise HTTPException(status_code=404, detail="Intent not found.")
    if payload.description is not None:
        intent.description = payload.description
    if payload.training_examples is not None:
        intent.training_examples = payload.training_examples
    if payload.response_template is not None:
        intent.response_template = payload.response_template
    intent.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(intent)
    return IntentOut.model_validate(intent)


@router.delete("/{intent_id}", status_code=204)
def delete_intent(
    intent_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> None:
    intent = db.query(Intent).filter(Intent.id == intent_id).first()
    if intent is None:
        raise HTTPException(status_code=404, detail="Intent not found.")
    db.delete(intent)
    db.commit()
