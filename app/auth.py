"""Authentication router – POST /token returns a signed JWT.

Fake user store with pre-hashed passwords (bcrypt).
In a real deployment these come from the database.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm

from app.config import Settings
from app.database import get_settings
from app.security import create_access_token, hash_password, verify_password

router = APIRouter(tags=["auth"])

# Pre-hashed at startup (bcrypt is slow by design; two hashes ≈ <1 s total).
_USERS: dict[str, dict] = {
    "admin": {
        "username": "admin",
        "hashed_password": hash_password("secret"),
        "roles": ["admin", "user"],
    },
    "user": {
        "username": "user",
        "hashed_password": hash_password("password"),
        "roles": ["user"],
    },
}


@router.post("/token", summary="Obtain a JWT access token")
def login(
    form: OAuth2PasswordRequestForm = Depends(),
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    record = _USERS.get(form.username)
    if not record or not verify_password(form.password, record["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = create_access_token(
        subject=record["username"],
        settings=settings,
        roles=record["roles"],
    )
    return {"access_token": token, "token_type": "bearer"}
