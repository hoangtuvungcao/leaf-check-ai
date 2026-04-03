from datetime import timedelta
from typing import Any, Union
from jose import jwt
from passlib.context import CryptContext
from app.core.config import cai_dat
from app.utils.time_utils import utc_now

ACCESS_TOKEN_EXPIRE_MINUTES = cai_dat.ACCESS_TOKEN_EXPIRE_MINUTES
ALGORITHM = "HS256"
SECRET_KEY = cai_dat.SECRET_KEY
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password[:72], hashed_password)

def get_password_hash(password: str) -> str:
    return pwd_context.hash(password[:72])

def create_access_token(subject: Union[str, Any], expires_delta: timedelta = None) -> str:
    if expires_delta:
        expire = utc_now() + expires_delta
    else:
        expire = utc_now() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode = {"exp": expire, "sub": str(subject)}
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt
