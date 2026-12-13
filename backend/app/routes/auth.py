import logging
import time

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..models import LoginAttempt, User
from ..schemas import LoginInput
from ..security import COOKIE_NAME, SignedIn, create_session, get_db, hash_token, passwords, require_session, session_payload

logger = logging.getLogger(__name__)
router = APIRouter(prefix='/auth', tags=['Authentication'])
DUMMY_HASH = passwords.hash('constant-time-password-comparison')


@router.get('/config')
def config(request: Request):
    return {'ssoEnabled': request.app.state.settings.sso_enabled, 'manualEnabled': True}


@router.post('/login')
def login(body: LoginInput, request: Request, response: Response, db: Session = Depends(get_db)):
    email = str(body.email).lower()
    identifier = hash_token(email + '|' + (request.client.host if request.client else 'unknown'))
    recent = db.scalar(select(func.count()).select_from(LoginAttempt).where(LoginAttempt.identifier == identifier, LoginAttempt.created_at > time.time() - 60))
    if recent >= 10:
        raise HTTPException(429, 'Too many sign-in attempts. Try again in a minute.', headers={'Retry-After': '60'})
    db.execute(delete(LoginAttempt).where(LoginAttempt.created_at < time.time() - 3600))
    user = db.scalar(select(User).where(User.email == email))
    valid = passwords.verify(body.password.get_secret_value(), user.password_hash if user and user.password_hash else DUMMY_HASH)
    if not user or not user.active or not user.password_hash or not valid:
        db.add(LoginAttempt(identifier=identifier, created_at=time.time()))
        db.commit()
        raise HTTPException(401, 'The email or password is incorrect.')
    db.execute(delete(LoginAttempt).where(LoginAttempt.identifier == identifier))
    return create_session(request, response, db, user, 'manual')


@router.get('/me')
def me(auth: SignedIn = Depends(require_session)):
    return session_payload(auth)


@router.post('/logout')
def logout(response: Response, auth: SignedIn = Depends(require_session), db: Session = Depends(get_db)):
    db.delete(auth.session)
    db.commit()
    response.delete_cookie(COOKIE_NAME, path='/')
    return {'ok': True}


@router.get('/sso/login')
async def sso_login(request: Request):
    settings = request.app.state.settings
    if not settings.sso_enabled:
        raise HTTPException(503, 'Company SSO is not configured. Set the OIDC environment values first.')
    return await request.app.state.oauth.company.authorize_redirect(request, settings.public_base_url.rstrip('/') + '/api/auth/sso/callback')


@router.get('/sso/callback')
async def sso_callback(request: Request, db: Session = Depends(get_db)):
    settings = request.app.state.settings
    if not settings.sso_enabled:
        raise HTTPException(503, 'Company SSO is not configured.')
    try:
        token = await request.app.state.oauth.company.authorize_access_token(request)
        claims = token.get('userinfo')
        if not claims or not claims.get('sub') or claims.get('email_verified') is not True:
            raise ValueError('A verified company email is required')
        email = str(claims['email']).lower()
        domains = {domain.strip().lower() for domain in settings.oidc_allowed_domains.split(',') if domain.strip()}
        if domains and email.split('@')[-1] not in domains:
            raise ValueError('Email domain is not allowed')
        subject = settings.oidc_issuer.rstrip('/') + '|' + claims['sub']
        user = db.scalar(select(User).where(User.oidc_subject == subject))
        if not user:
            user = db.scalar(select(User).where(User.email == email))
            if user and user.oidc_subject and user.oidc_subject != subject:
                raise ValueError('Identity mismatch')
            if not user:
                user = User(email=email, name=str(claims.get('name', email))[:100])
                db.add(user)
            user.oidc_subject = subject
            db.flush()
        if not user.active:
            raise ValueError('Account disabled')
        response = RedirectResponse(settings.frontend_origin, status_code=303)
        create_session(request, response, db, user, 'sso')
        return response
    except Exception as error:
        logger.warning('OIDC SSO callback failed: %s', type(error).__name__)
        db.rollback()
        return RedirectResponse(settings.frontend_origin.rstrip('/') + '/?auth_error=sso', status_code=303)
