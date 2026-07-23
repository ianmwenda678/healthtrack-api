from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlmodel import Session, select
from datetime import datetime, timedelta
import secrets
from typing import Optional

from database.session import get_session, create_db_and_tables
from models.user import User, UserCreate, UserResponse, UserUpdate
from models.patient import Patient
from models.blacklist import TokenBlacklist
from auth import (
    hash_password, verify_password, create_access_token,
    get_current_user, get_current_active_user, get_current_doctor,
    get_current_admin, decode_access_token,
    RESET_TOKEN_EXPIRE_MINUTES
)

app = FastAPI(title="HealthTrack API", version="1.0.0")

@app.on_event("startup")
def on_startup():
    create_db_and_tables()

@app.get("/")
def root():
    return {"message": "HealthTrack API is running!"}

@app.get("/health")
def health():
    return {"status": "healthy"}

@app.post("/register", response_model=UserResponse, status_code=201)
def register_user(user_data: UserCreate, session: Session = Depends(get_session)):
    statement = select(User).where(User.username == user_data.username)
    existing_user = session.exec(statement).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username already exists"
        )
    
    statement = select(User).where(User.email == user_data.email)
    existing_email = session.exec(statement).first()
    if existing_email:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already exists"
        )
    
    hashed_password = hash_password(user_data.password)
    user = User(
        username=user_data.username,
        email=user_data.email,
        hashed_password=hashed_password,
        full_name=user_data.full_name,
        role=user_data.role
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    
    return user

@app.post("/login")
def login_user(
    form_data: OAuth2PasswordRequestForm = Depends(),
    session: Session = Depends(get_session)
):
    statement = select(User).where(User.username == form_data.username)
    user = session.exec(statement).first()
    
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive"
        )
    
    user.last_login = datetime.utcnow()
    session.commit()
    
    access_token = create_access_token({"sub": user.username})
    return {
        "access_token": access_token,
        "token_type": "bearer"
    }

@app.post("/logout")
def logout_user(current_user: User = Depends(get_current_user)):
    return {"message": "Successfully logged out. Please remove your token client-side."}

@app.post("/forgot-password")
def forgot_password(email: str, session: Session = Depends(get_session)):
    statement = select(User).where(User.email == email)
    user = session.exec(statement).first()
    
    if not user:
        return {"message": "If an account with this email exists, a reset token has been sent"}
    
    reset_token = secrets.token_urlsafe(32)
    expires_at = datetime.utcnow() + timedelta(minutes=RESET_TOKEN_EXPIRE_MINUTES)
    
    user.reset_token = reset_token
    user.reset_token_expires = expires_at
    session.commit()
    
    return {
        "message": "Password reset email sent (simulated)",
        "reset_token": reset_token
    }

@app.post("/reset-password")
def reset_password(token: str, new_password: str, session: Session = Depends(get_session)):
    statement = select(User).where(
        User.reset_token == token,
        User.reset_token_expires > datetime.utcnow()
    )
    user = session.exec(statement).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset token"
        )
    
    user.hashed_password = hash_password(new_password)
    user.reset_token = None
    user.reset_token_expires = None
    session.commit()
    
    return {"message": "Password has been reset successfully"}

@app.get("/users/me", response_model=UserResponse)
def get_current_user_profile(current_user: User = Depends(get_current_active_user)):
    return current_user

@app.put("/users/me", response_model=UserResponse)
def update_current_user_profile(
    user_update: UserUpdate,
    current_user: User = Depends(get_current_active_user),
    session: Session = Depends(get_session)
):
    if user_update.full_name is not None:
        current_user.full_name = user_update.full_name
    if user_update.email is not None:
        statement = select(User).where(
            User.email == user_update.email,
            User.id != current_user.id
        )
        existing = session.exec(statement).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email already in use"
            )
        current_user.email = user_update.email
    if user_update.is_active is not None:
        current_user.is_active = user_update.is_active
    
    current_user.updated_at = datetime.utcnow()
    session.commit()
    session.refresh(current_user)
    
    return current_user

@app.get("/users", response_model=list[UserResponse])
def list_users(
    skip: int = 0,
    limit: int = 10,
    role: Optional[str] = None,
    current_user: User = Depends(get_current_admin),
    session: Session = Depends(get_session)
):
    statement = select(User)
    if role:
        statement = statement.where(User.role == role)
    users = session.exec(statement.offset(skip).limit(limit)).all()
    return users

@app.get("/patients", response_model=list)
def list_patients(
    skip: int = 0,
    limit: int = 10,
    current_user: User = Depends(get_current_doctor),
    session: Session = Depends(get_session)
):
    statement = select(Patient)
    if current_user.role == "doctor":
        statement = statement.where(Patient.doctor_id == current_user.id)
    patients = session.exec(statement.offset(skip).limit(limit)).all()
    return patients

@app.get("/patients/{patient_id}")
def get_patient(
    patient_id: int,
    current_user: User = Depends(get_current_active_user),
    session: Session = Depends(get_session)
):
    statement = select(Patient).where(Patient.id == patient_id)
    patient = session.exec(statement).first()
    
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patient not found"
        )
    
    if current_user.role == "admin":
        return patient
    elif current_user.role == "doctor" and patient.doctor_id == current_user.id:
        return patient
    elif current_user.role == "patient" and patient.user_id == current_user.id:
        return patient
    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access this patient's records"
        )
