
from fastapi import APIRouter, HTTPException, status, Depends

from app.schemas import (
    RegisterRequest,
    LoginRequest,
    UserResponse,
    TokenResponse
)

from app.auth import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user
)

from database.database import (
    create_user,
    get_user_by_email
)


router = APIRouter(tags=["Authentication"])


# USER REGISTRATION
@router.post("/register", response_model=UserResponse)
def register_user(user: RegisterRequest):

    # Check whether email already exists
    existing_user = get_user_by_email(user.email)

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered"
        )

    # Hash password before storing it
    hashed_password = hash_password(user.password)

    # Save user in database
    user_id = create_user(
        user.name,
        user.email,
        hashed_password
    )

    return {
        "id": user_id,
        "name": user.name,
        "email": user.email
    }


# USER LOGIN
@router.post("/login", response_model=TokenResponse)
def login_user(user: LoginRequest):

    # Find user by email
    existing_user = get_user_by_email(user.email)

    if not existing_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )

    # Verify password
    if not verify_password(
        user.password,
        existing_user["hashed_password"]
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )

    # Generate JWT token
    access_token = create_access_token(
        existing_user["id"]
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "id": existing_user["id"],
            "name": existing_user["name"],
            "email": existing_user["email"]
        }
    }

# GET CURRENT LOGGED-IN USER
@router.get("/me", response_model=UserResponse)
def read_current_user(
    current_user=Depends(get_current_user)
):

    return {
        "id": current_user["id"],
        "name": current_user["name"],
        "email": current_user["email"]
    }
