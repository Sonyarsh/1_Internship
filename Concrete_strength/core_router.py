from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

import core_model
import core_schemas
from core_calc import catalog, evaluate
from database import get_session
from deps import get_current_user, require_admin
from protocol_lifecycle import resolve_protocol_user_id, validate_order_for_kind
from user_model import User

router = APIRouter()


def _accessible(db: Session, item_id: int, user: User) -> core_model.CoreStrengthTest:
    q = db.query(core_model.CoreStrengthTest).filter(
        core_model.CoreStrengthTest.id == item_id
    )
    if user.role != "admin":
        q = q.filter(core_model.CoreStrengthTest.user_id == user.id)
    item = q.first()
    if item is None:
        raise HTTPException(status_code=404, detail="Протокол не найден")
    return item


def _fill(item: core_model.CoreStrengthTest, data: core_schemas.CoreCreate) -> None:
    payload = data.model_dump()
    for key, value in payload.items():
        setattr(item, key, value)
    try:
        result = evaluate(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    for key, value in result.items():
        setattr(item, key, value)


@router.get("/catalog")
def core_catalog(_user: User = Depends(get_current_user)):
    return catalog()


@router.post("/", response_model=core_schemas.CoreResponse, status_code=201)
def create_core(
    data: core_schemas.CoreCreate,
    db: Session = Depends(get_session),
    current_admin: User = Depends(require_admin),
):
    order_id = validate_order_for_kind(db, "core", data.service_order_id)
    item = core_model.CoreStrengthTest(
        user_id=resolve_protocol_user_id(db, order_id, current_admin.id)
    )
    _fill(item, data)
    item.service_order_id = order_id
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.get("/", response_model=list[core_schemas.CoreResponse])
def list_core(
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    q = db.query(core_model.CoreStrengthTest)
    if current_user.role != "admin":
        q = q.filter(core_model.CoreStrengthTest.user_id == current_user.id)
    return q.order_by(core_model.CoreStrengthTest.id.desc()).all()


@router.get("/{item_id}", response_model=core_schemas.CoreResponse)
def get_core(
    item_id: int,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    return _accessible(db, item_id, current_user)


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_core(
    item_id: int,
    db: Session = Depends(get_session),
    current_admin: User = Depends(require_admin),
):
    item = _accessible(db, item_id, current_admin)
    db.delete(item)
    db.commit()
    return None
