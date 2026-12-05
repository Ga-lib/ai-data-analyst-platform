from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.security import decode_access_token
from app.repositories.user_repository import UserRepository

bearer_scheme = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> dict:
    """
    Decodes the JWT from the Authorization header, looks up the user
    in Firestore, and returns their data. Raises 401 if the token is
    missing, invalid, expired, or the user no longer exists.
    """
    token = credentials.credentials

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    user_id = decode_access_token(token)
    if user_id is None:
        raise credentials_exception

    repo = UserRepository()
    user_data = repo.get_by_id(user_id)
    if user_data is None:
        raise credentials_exception

    user_data["id"] = user_id
    return user_data