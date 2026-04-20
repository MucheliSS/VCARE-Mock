from __future__ import annotations

from ..repositories.base import StudyRepository
from ..seed import hash_password


class AuthService:
    def __init__(self, repository: StudyRepository) -> None:
        self.repository = repository

    def authenticate(self, email: str, password: str):
        user = self.repository.get_user_by_email(email.strip())
        if user is None or not user.is_active:
            return None
        if user.password_hash != hash_password(password):
            return None
        return user

    def get_user(self, user_id: str | None):
        if not user_id:
            return None
        return self.repository.get_user_by_id(user_id)

