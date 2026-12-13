import hashlib
import secrets
import time
from dataclasses import dataclass

from cryptography.fernet import Fernet
from fastapi import Depends, Header, HTTPException, Request, Response
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from .models import AuthSession, User

passwords = PasswordHash.recommended()
COOKIE_NAME = 'wsr_session'


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def get_db(request: Request):
    with request.app.state.db() as db:
        yield db


@dataclass
class SignedIn:
    user: User
    session: AuthSession


def require_session(request: Request, db: Session = Depends(get_db), csrf_token: str | None = Header(default=None, alias='X-CSRF-Token')) -> SignedIn:
    token = request.cookies.get(COOKIE_NAME, '')
    session = db.get(AuthSession, hash_token(token)) if token else None
    if session is None or session.expires_at <= time.time():
        raise HTTPException(401, 'Please sign in to continue.')
    user = db.get(User, session.user_id)
    if not user or not user.active:
        raise HTTPException(401, 'Please sign in to continue.')
    if request.method not in {'GET', 'HEAD', 'OPTIONS'}:
        provided = csrf_token or ''
        if not secrets.compare_digest(provided, session.csrf_token):
            raise HTTPException(403, 'The session check failed. Refresh and try again.')
    return SignedIn(user, session)


def session_payload(auth: SignedIn):
    return {'user': {'name': auth.user.name, 'email': auth.user.email, 'method': auth.session.method}, 'csrfToken': auth.session.csrf_token}


def create_session(request: Request, response: Response, db: Session, user: User, method: str):
    old = request.cookies.get(COOKIE_NAME)
    if old:
        previous = db.get(AuthSession, hash_token(old))
        if previous:
            db.delete(previous)
    token = secrets.token_urlsafe(40)
    record = AuthSession(token_hash=hash_token(token), user_id=user.id, csrf_token=secrets.token_hex(32), method=method, expires_at=time.time() + request.app.state.settings.session_hours * 3600)
    db.add(record)
    db.commit()
    response.set_cookie(COOKIE_NAME, token, httponly=True, secure=request.app.state.settings.cookie_secure, samesite='lax', max_age=request.app.state.settings.session_hours * 3600, path='/')
    return session_payload(SignedIn(user, record))


def encrypt(request: Request, value: str) -> str:
    return Fernet(request.app.state.settings.credential_key.encode()).encrypt(value.encode()).decode()


def decrypt(settings, value: str | None) -> str | None:
    if not value:
        return None
    return Fernet(settings.credential_key.encode()).decrypt(value.encode()).decode()
