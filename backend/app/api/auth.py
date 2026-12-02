from fastapi import APIRouter, HTTPException, status, Depends
from datetime import datetime
from app.schemas.models import AuthSignupRequest, AuthLoginRequest
from app.core.security import hash_password, create_access_token, get_current_user
from app.core.database import get_database
import logging

logger = logging.getLogger(__name__)

router = APIRouter()

# Hardcoded open demo credentials (no database lookup required)
DEMO_USER_ID = "000000000000000000000001"
DEMO_EMAIL = "demo@mindtrace.com"
DEMO_USERNAME = "demo"
DEMO_PASSWORD = "DemoPass123!"

DEMO_USER = {
    "id": DEMO_USER_ID,
    "email": DEMO_EMAIL,
    "username": DEMO_USERNAME,
    "name": "Demo User",
    "full_name": "Demo User",
    "avatar_url": None,
    "theme_preference": "dark",
    "wellness_score": 75.0,
    "created_at": "2026-01-01T00:00:00",
    "updated_at": "2026-01-01T00:00:00",
    "guardian_email": "guardian@mindtrace.com",
    "age": 25,
    "gender": "other",
    "interests": ["Mindfulness", "Music", "Nature"],
    "background_tracking_enabled": False,
    "report_frequency": "daily",
    "report_enabled": True,
}


def _serialize_user(user: dict) -> dict:
    return {
        "id": str(user["_id"]),
        "email": user.get("email"),
        "username": user.get("username"),
        "name": user.get("name"),
        "full_name": user.get("name"),
        "avatar_url": user.get("avatar_url"),
        "theme_preference": user.get("theme_preference", "dark"),
        "wellness_score": user.get("wellness_score", 50.0),
        "created_at": user.get("created_at").isoformat() if user.get("created_at") else None,
        "updated_at": user.get("updated_at").isoformat() if user.get("updated_at") else None,
        "guardian_email": user.get("guardian_email"),
        "age": user.get("age"),
        "gender": user.get("gender"),
        "interests": user.get("interests", []),
        "background_tracking_enabled": user.get("background_tracking_enabled", False),
        "report_frequency": user.get("report_frequency", "daily"),
        "report_enabled": user.get("report_enabled", True),
    }


@router.post("/signup")
async def signup(user_data: AuthSignupRequest):
    """Register a new user"""
    try:
        db = get_database()
        if db is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Database connection is not available."
            )
        name = user_data.name or user_data.full_name or user_data.email.split("@")[0]
        username = user_data.username or name.lower().replace(" ", "_")
        
        # Check if email already exists
        existing = await db.users.find_one({"email": user_data.email})
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered"
            )
        
        # Create new user
        user_dict = {
            "email": user_data.email,
            "username": username,
            "name": name,
            "hashed_password": hash_password(user_data.password),
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
            "theme_preference": "dark",
            "wellness_score": 50.0,
            "avatar_url": None,
            "guardian_email": user_data.guardian_email,
            "age": user_data.age,
            "gender": user_data.gender,
            "interests": user_data.interests or []
        }
        
        result = await db.users.insert_one(user_dict)
        
        # Create access token
        access_token = create_access_token(
            data={"sub": str(result.inserted_id), "email": user_data.email}
        )
        response_user = {**user_dict, "_id": result.inserted_id}
        
        return {
            "access_token": access_token,
            "token_type": "bearer",
            "user_id": str(result.inserted_id),
            "user": _serialize_user(response_user)
        }
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Signup failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Signup failed: {exc}"
        )


@router.post("/login")
async def login(credentials: AuthLoginRequest):
    """Open hardcoded login without hitting the database for credentials."""
    identifier = (credentials.email or credentials.username or "").strip().lower()

    if identifier not in {DEMO_EMAIL, DEMO_USERNAME} or credentials.password != DEMO_PASSWORD:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid credentials. Use {DEMO_EMAIL} (or {DEMO_USERNAME}) / {DEMO_PASSWORD}",
        )

    access_token = create_access_token(
        data={"sub": DEMO_USER_ID, "email": DEMO_EMAIL}
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user_id": DEMO_USER_ID,
        "user": DEMO_USER,
    }


@router.post("/refresh")
async def refresh_token(current_user: dict = Depends(get_current_user)):
    """Refresh access token"""
    access_token = create_access_token(
        data={"sub": current_user["sub"], "email": current_user.get("email", "")}
    )
    
    return {
        "access_token": access_token,
        "token_type": "bearer"
    }
