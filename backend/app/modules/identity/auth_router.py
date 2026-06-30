from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from jose import JWTError
from app.core.database import get_db
from app.core.security import (
    hash_password, verify_password,
    create_access_token, create_refresh_token, decode_token,
)
from app.models import User, StaffUser, Role

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


class LoginRequest(BaseModel):
    email: str
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class SetupRequest(BaseModel):
    email: str
    password: str
    name: str


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(User, StaffUser)
        .join(StaffUser, StaffUser.id == User.id)
        .where(User.email == body.email, User.type == "staff")
    )
    row = result.first()
    if not row or not verify_password(body.password, row.StaffUser.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    return TokenResponse(
        access_token=create_access_token(row.User.id),
        refresh_token=create_refresh_token(row.User.id),
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh(body: RefreshRequest, db: AsyncSession = Depends(get_db)):
    try:
        user_id = decode_token(body.refresh_token, expected_type="refresh")
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")

    result = await db.execute(select(User).where(User.id == user_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")

    return TokenResponse(
        access_token=create_access_token(user_id),
        refresh_token=create_refresh_token(user_id),
    )


@router.post("/setup", status_code=201)
async def setup_first_admin(body: SetupRequest, db: AsyncSession = Depends(get_db)):
    """One-time endpoint to create the first admin user. Disabled once an admin exists."""
    existing = await db.execute(select(User).where(User.type == "staff"))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=403, detail="Setup already complete. Use /login.")

    # Create admin role
    role = Role(name="Hospital Admin", permissions={"all": True})
    db.add(role)
    await db.flush()

    # Create user
    user = User(type="staff", email=body.email)
    db.add(user)
    await db.flush()

    # Create staff record with hashed password
    staff = StaffUser(id=user.id, password_hash=hash_password(body.password), role_id=role.id)
    db.add(staff)
    await db.commit()

    return {"detail": "Admin created. Use /login to get your token."}
