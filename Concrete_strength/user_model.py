from sqlalchemy import BigInteger, Column, Integer, String
from database import Base


class User(Base):
    """Пользователь сайта (регистрация / вход)."""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    phone = Column(String(30), nullable=True)
    telegram_id = Column(BigInteger, unique=True, nullable=True, index=True)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, default="user")
