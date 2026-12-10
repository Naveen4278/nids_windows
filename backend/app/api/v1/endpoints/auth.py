from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.database.session import get_db
from backend.app.database.models.user import UserModel, UserRole
from backend.app.schemas.user import UserRegister, UserLogin, UserResponse, Token
from backend.app.core.security import get_password_hash, verify_password, create_access_token, require_authenticated_user, require_role
router = APIRouter()

@router.post('/register', response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: UserRegister, db: AsyncSession=Depends(get_db)):
    result = await db.execute(select(UserModel).where(UserModel.email == payload.email))
    existing = result.scalars().first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail='A user with this email address already exists.')
    user = UserModel(email=payload.email, full_name=payload.full_name, hashed_password=get_password_hash(payload.password), role=payload.role, is_active=True)
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user

@router.post('/login', response_model=Token)
async def login(payload: UserLogin, db: AsyncSession=Depends(get_db)):
    result = await db.execute(select(UserModel).where(UserModel.email == payload.email))
    user = result.scalars().first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Invalid email or password', headers={'WWW-Authenticate': 'Bearer'})
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail='User account is inactive')
    token = create_access_token(subject=str(user.id))
    return Token(access_token=token, token_type='bearer', user=UserResponse.model_validate(user))

@router.get('/me', response_model=UserResponse)
async def get_me(current_user: UserModel=Depends(require_authenticated_user)):
    return current_user

@router.get('/admin-only', response_model=UserResponse)
async def admin_only_access(current_user: UserModel=Depends(require_role([UserRole.ADMIN]))):
    return current_user

@router.get('/users', response_model=List[UserResponse])
async def list_users(db: AsyncSession=Depends(get_db), current_user: UserModel=Depends(require_role([UserRole.ADMIN]))):
    result = await db.execute(select(UserModel).order_by(UserModel.created_at.desc()))
    return result.scalars().all()
