"""Anonymous pseudonymous accounts with bearer tokens. No e-mail, no real name.

Roadmap (see plan §6): verify "one human = one account" once through a third party
(e.g. FranceConnect) and store only a hash of that proof, never the identity.
"""
import hashlib
import random
import secrets
from typing import Optional

from fastapi import Depends, Header, HTTPException
from sqlmodel import Session, select

from .config import settings
from .db import get_session
from .models import User

ANIMALS = ["Hibou", "Chouette", "Renard", "Loutre", "Héron", "Lynx", "Castor", "Mésange", "Cerf", "Blaireau", "Martinet", "Salamandre"]
TRAITS = ["Lucide", "Rationnel", "Curieux", "Posé", "Têtu", "Nuancé", "Patient", "Attentif", "Sceptique", "Serein", "Pensif", "Franc"]


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def random_pseudo(session: Session) -> str:
    rng = random.SystemRandom()
    for _ in range(50):
        pseudo = f"{rng.choice(ANIMALS)}_{rng.choice(TRAITS)}_{rng.randint(10, 999)}"
        if not session.exec(select(User).where(User.pseudo == pseudo)).first():
            return pseudo
    return f"Anonyme_{secrets.token_hex(4)}"


def issue_token(user: User) -> str:
    token = secrets.token_urlsafe(24)
    user.token_hash = hash_token(token)
    return token


def _bearer(authorization: Optional[str]) -> Optional[str]:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return None


def optional_user(authorization: Optional[str] = Header(default=None), session: Session = Depends(get_session)) -> Optional[User]:
    token = _bearer(authorization)
    if not token:
        return None
    return session.exec(select(User).where(User.token_hash == hash_token(token))).first()


def current_user(user: Optional[User] = Depends(optional_user)) -> User:
    if user is None:
        raise HTTPException(401, "Create an anonymous account with POST /api/auth/anonymous and send 'Authorization: Bearer <token>'.")
    return user


def require_admin(x_admin_token: Optional[str] = Header(default=None)) -> None:
    if not x_admin_token or not secrets.compare_digest(x_admin_token, settings.admin_token):
        raise HTTPException(403, "Admin token required (header X-Admin-Token).")
