from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

import models
import schemas
from database import get_session
from deps import get_current_user, require_admin
from protocol_lifecycle import resolve_protocol_user_id, validate_order_for_kind
from user_model import User

router = APIRouter()


def get_accessible_record(db: Session, item_id: int, user: User) -> models.ConcreteStrength:
    """Запись существует и доступна пользователю (владелец или admin)."""
    q = db.query(models.ConcreteStrength).filter(models.ConcreteStrength.id == item_id)
    if user.role != "admin":
        q = q.filter(models.ConcreteStrength.user_id == user.id)
    item = q.first()
    if item is None:
        raise HTTPException(status_code=404, detail="Запись не найдена")
    return item


@router.post("/", response_model=schemas.ConcreteStrengthResponse, status_code=201)
def create_record(
    data: schemas.ConcreteStrengthCreate,
    db: Session = Depends(get_session),
    current_admin: User = Depends(require_admin),
):
    payload = data.model_dump()
    order_id = validate_order_for_kind(
        db, "compression", payload.get("service_order_id")
    )
    payload["service_order_id"] = order_id
    db_item = models.ConcreteStrength(**payload)
    db_item.user_id = resolve_protocol_user_id(db, order_id, current_admin.id)
    db_item.calculate_fields()
    db.add(db_item)
    db.commit()
    db.refresh(db_item)
    return db_item


@router.get("/", response_model=List[schemas.ConcreteStrengthResponse])
def get_all_records(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    q = db.query(models.ConcreteStrength)
    if current_user.role != "admin":
        q = q.filter(models.ConcreteStrength.user_id == current_user.id)
    return q.order_by(models.ConcreteStrength.id.desc()).offset(skip).limit(limit).all()


@router.get("/{item_id}", response_model=schemas.ConcreteStrengthResponse)
def get_record(
    item_id: int,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    return get_accessible_record(db, item_id, current_user)


@router.patch("/{item_id}", response_model=schemas.ConcreteStrengthResponse)
def update_record(
    item_id: int,
    data: schemas.ConcreteStrengthCreate,
    db: Session = Depends(get_session),
    current_admin: User = Depends(require_admin),
):
    item = get_accessible_record(db, item_id, current_admin)
    payload = data.model_dump()
    if "service_order_id" in payload:
        payload["service_order_id"] = validate_order_for_kind(
            db, "compression", payload.get("service_order_id")
        )
    for key, value in payload.items():
        setattr(item, key, value)
    if payload.get("service_order_id") is not None:
        item.user_id = resolve_protocol_user_id(
            db, payload.get("service_order_id"), item.user_id or current_admin.id
        )
    item.calculate_fields()
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_record(
    item_id: int,
    db: Session = Depends(get_session),
    current_admin: User = Depends(require_admin),
):
    item = get_accessible_record(db, item_id, current_admin)
    db.delete(item)
    db.commit()
    return None
