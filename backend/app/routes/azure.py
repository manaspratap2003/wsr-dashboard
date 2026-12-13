from fastapi import APIRouter, Depends, Request
from pydantic import SecretStr, field_validator
from sqlalchemy.orm import Session
from ..models import AzureAccount
from ..schemas import InputModel
from ..security import SignedIn, encrypt, get_db, require_session
from ..services.azure_accounts import PROJECTS, accounts, check_account, owned_account

router = APIRouter(prefix='/azure', tags=['Personal Azure connections'])


class TokenInput(InputModel):
    token: SecretStr

    @field_validator('token')
    @classmethod
    def valid_token(cls, value):
        token = value.get_secret_value()
        if not 20 <= len(token) <= 512 or not token.isascii() or any(char.isspace() for char in token):
            raise ValueError('Enter a valid PAT without spaces.')
        return value



@router.get('')
def list_accounts(auth: SignedIn = Depends(require_session), db: Session = Depends(get_db)):
    saved = {row.workstream_id: row for row in accounts(db, auth.user.id)}
    return [{'id': key, **project, 'connected': key in saved, 'health': saved[key].health_status if key in saved else 'not_configured', 'checkedAt': saved[key].checked_at if key in saved else None} for key, project in PROJECTS.items()]


@router.put('/{key}')
def save(key: str, body: TokenInput, request: Request, auth: SignedIn = Depends(require_session), db: Session = Depends(get_db)):
    row = owned_account(db, auth.user.id, key)
    if row is None:
        row = AzureAccount(user_id=auth.user.id, workstream_id=key, version=0)
        db.add(row)
    row.credential_cipher = encrypt(request, body.token.get_secret_value())
    row.version += 1
    row.health_status = 'unknown'
    row.checked_at = None
    db.commit()
    return {'ok': True}


@router.delete('/{key}')
def disconnect(key: str, auth: SignedIn = Depends(require_session), db: Session = Depends(get_db)):
    row = owned_account(db, auth.user.id, key)
    if row:
        db.delete(row)
        db.commit()
    return {'ok': True}


@router.post('/{key}/check')
async def check(key: str, request: Request, auth: SignedIn = Depends(require_session), db: Session = Depends(get_db)):
    return await check_account(request.app, auth.user.id, key, db)
