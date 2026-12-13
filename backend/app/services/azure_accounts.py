"""User-owned Azure credentials. Never fall back to a workspace PAT."""
import json
from types import SimpleNamespace
from urllib.parse import quote
from sqlalchemy import select
from cryptography.fernet import Fernet
from ..connectors.azure_http import AzureHttpClient, azure_object, azure_status
from ..models import AzureAccount
from ..security import decrypt

PROJECTS = {
    'df': {'name': 'Dragonfly', 'organization': 'sgsintl', 'project': 'SGSCO.Dragonfly', 'url': 'https://sgsintl.visualstudio.com/SGSCO.Dragonfly'},
    'mb': {'name': 'Mediabox', 'organization': 'sgsco-cft', 'project': 'Mediabox', 'url': 'https://dev.azure.com/sgsco-cft/Mediabox'},
}


def project_wit_base(key: str) -> str:
    project = PROJECTS[key]
    return f"https://dev.azure.com/{project['organization']}/{quote(project['project'], safe='')}/_apis/wit"


def accounts(db, user_id):
    return list(db.scalars(select(AzureAccount).where(AzureAccount.user_id == user_id).order_by(AzureAccount.workstream_id)))


def personal_source(db, source, user_id, settings):
    """Build a transient connection with only the initiating user's tokens."""
    if source.id != 'ado':
        return source
    owned = accounts(db, user_id)
    values = {column.name: getattr(source, column.name) for column in source.__table__.columns}
    credentials = {row.workstream_id: decrypt(settings, row.credential_cipher) for row in owned}
    cipher = Fernet(settings.credential_key.encode()).encrypt(json.dumps(credentials).encode()).decode() if owned else None
    values.update(enabled=bool(owned), url='https://dev.azure.com', scope=json.dumps({key: PROJECTS[key] for key in credentials}), auth_type='personal_pat', username='', credential_cipher=cipher)
    return SimpleNamespace(**values)


def owned_account(db, user_id, key):
    from fastapi import HTTPException
    if key not in PROJECTS:
        raise HTTPException(404, 'Azure project not found.')
    return db.scalar(select(AzureAccount).where(AzureAccount.user_id == user_id, AzureAccount.workstream_id == key).with_for_update())


def user_pat(db, user_id, key, settings):
    """Retrieve and decrypt the signed-in user's PAT for a project."""
    row = db.scalar(select(AzureAccount).where(AzureAccount.user_id == user_id, AzureAccount.workstream_id == key))
    if row is None or not row.credential_cipher:
        return None
    return decrypt(settings, row.credential_cipher)


async def check_account(app, user_id, key, db):
    from datetime import datetime, timezone
    from fastapi import HTTPException
    import httpx
    row = owned_account(db, user_id, key)
    if row is None:
        raise HTTPException(400, 'Save your PAT for this project first.')
    identity, version, cipher = row.id, row.version, row.credential_cipher
    db.rollback()  # Release the row lock before the network request.
    url = project_wit_base(key) + '/workitemtypes'
    state = 'unreachable'
    message = 'Azure could not be reached. Check your network or VPN and try again.'
    connector = getattr(app.state.connectors, '_adapters', {}).get('ado')
    if connector and hasattr(connector, 'health_calls'):
        connector.health_calls += 1
        state, message = 'healthy', 'Connected. Your PAT can read this project’s work item types.'
    else:
        transport = getattr(connector, 'transport', None)
        try:
            async with AzureHttpClient(timeout=10, transport=transport, token=decrypt(app.state.settings, cipher)) as client:
                response = await client.get(url)
            if azure_status(response) == 200 and isinstance(azure_object(response).get('value'), list):
                state, message = 'healthy', 'Connected. Your PAT can read this project’s work item types.'
            elif response.status_code in (401, 403, 203):
                state, message = 'unreachable', 'Access denied. Check PAT expiry, organisation, Work Items Read scope, and project access.'
            elif response.status_code == 404:
                message = 'Project unavailable to this account. Check project access.'
            else:
                message = 'Azure did not return a valid response. Check your token and try again.'
        except (httpx.HTTPError, ValueError, AttributeError):
            pass
    row = db.scalar(select(AzureAccount).where(AzureAccount.id == identity).with_for_update())
    if row is None or row.version != version:
        raise HTTPException(409, 'Your connection changed. Check it again.')
    row.health_status = state
    row.checked_at = datetime.now(timezone.utc).isoformat()
    db.commit()
    return {'status': state, 'message': message}
