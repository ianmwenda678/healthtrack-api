import os

# Create directories
os.makedirs("models", exist_ok=True)
os.makedirs("database", exist_ok=True)

# database/session.py
with open("database/session.py", "w", encoding="utf-8") as f:
    f.write('''from sqlmodel import SQLModel, Session, create_engine
from typing import Generator

DATABASE_URL = "sqlite:///healthtrack.db"
engine = create_engine(DATABASE_URL, echo=True)

def create_db_and_tables():
    SQLModel.metadata.create_all(engine)

def get_session() -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session
''')

# database/__init__.py
with open("database/__init__.py", "w", encoding="utf-8") as f:
    f.write("")

# models/__init__.py
with open("models/__init__.py", "w", encoding="utf-8") as f:
    f.write("")

# models/user.py
with open("models/user.py", "w", encoding="utf-8") as f:
    f.write('''from sqlmodel import SQLModel, Field
from datetime import datetime
from typing import Optional

class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(unique=True, index=True, max_length=50)
    email: str = Field(unique=True, index=True)
    hashed_password: str
    full_name: str = Field(max_length=100)
    role: str = Field(default="patient")
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    last_login: Optional[datetime] = None
    two_factor_enabled: bool = Field(default=False)
    two_factor_secret: Optional[str] = None
    reset_token: Optional[str] = None
    reset_token_expires: Optional[datetime] = None

class UserCreate(SQLModel):
    username: str = Field(max_length=50)
    email: str
    password: str = Field(min_length=8)
    full_name: str = Field(max_length=100)
    role: str = Field(default="patient")

class UserLogin(SQLModel):
    username: str
    password: str

class UserResponse(SQLModel):
    id: int
    username: str
    email: str
    full_name: str
    role: str
    created_at: datetime
    is_active: bool
    two_factor_enabled: bool = False

class UserUpdate(SQLModel):
    full_name: Optional[str] = None
    email: Optional[str] = None
    is_active: Optional[bool] = None
''')

# models/patient.py
with open("models/patient.py", "w", encoding="utf-8") as f:
    f.write('''from sqlmodel import SQLModel, Field
from datetime import datetime
from typing import Optional

class Patient(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(foreign_key="user.id")
    doctor_id: Optional[int] = Field(foreign_key="user.id")
    medical_history: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class PatientCreate(SQLModel):
    user_id: int
    doctor_id: Optional[int] = None
    medical_history: Optional[str] = None

class PatientResponse(SQLModel):
    id: int
    user_id: int
    doctor_id: Optional[int]
    medical_history: Optional[str]
    created_at: datetime
''')

# models/blacklist.py
with open("models/blacklist.py", "w", encoding="utf-8") as f:
    f.write('''from sqlmodel import SQLModel, Field
from datetime import datetime
from typing import Optional

class TokenBlacklist(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    token: str = Field(unique=True)
    invalidated_at: datetime = Field(default_factory=datetime.utcnow)
    expires_at: datetime
''')

print("All model files created successfully!")