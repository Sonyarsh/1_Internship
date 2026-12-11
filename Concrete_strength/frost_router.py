from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

import frost_model
import frost_schemas
from database import get_session
from deps import get_current_user, require_admin
from frost_calc import catalog, evaluate
from protocol_lifecycle import resolve_protocol_user_id, validate_order_for_kind
from user_model import User

router = APIRouter()


def _accessible(db: Session, item_id: int, user: User) -> frost_model.FrostTest:
    q = db.query(frost_model.FrostTest).filter(frost_model.FrostTest.id == item_id)
    if user.role != "admin":
        q = q.filter(frost_model.FrostTest.user_id == user.id)
    item = q.first()
    if item is None:
        raise HTTPException(status_code=404, detail="Протокол не найден")
    return item


def _fill(item: frost_model.FrostTest, data: frost_schemas.FrostCreate) -> None:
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
def frost_catalog(_user: User = Depends(get_current_user)):
    return catalog()


@router.post("/", response_model=frost_schemas.FrostResponse, status_code=201)
def create_frost(
    data: frost_schemas.FrostCreate,
    db: Session = Depends(get_session),
    current_admin: User = Depends(require_admin),
):
    order_id = validate_order_for_kind(db, "frost", data.service_order_id)
    item = frost_model.FrostTest(
        user_id=resolve_protocol_user_id(db, order_id, current_admin.id)
    )
    _fill(item, data)
    item.service_order_id = order_id
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.get("/", response_model=list[frost_schemas.FrostResponse])
def list_frost(
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    q = db.query(frost_model.FrostTest)
    if current_user.role != "admin":
        q = q.filter(frost_model.FrostTest.user_id == current_user.id)
    return q.order_by(frost_model.FrostTest.id.desc()).all()


@router.get("/{item_id}", response_model=frost_schemas.FrostResponse)
def get_frost(
    item_id: int,
    db: Session = Depends(get_session),
    current_user: User = Depends(get_current_user),
):
    return _accessible(db, item_id, current_user)


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_frost(
    item_id: int,
    db: Session = Depends(get_session),
    current_admin: User = Depends(require_admin),
):
    item = _accessible(db, item_id, current_admin)
    db.delete(item)
    db.commit()
    return None
