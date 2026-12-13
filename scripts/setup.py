"""Create the single root environment file, preserving existing configuration."""
from pathlib import Path
import base64
import os
import secrets

root = Path(__file__).resolve().parents[1]
path = root / '.env'
if path.exists():
    print('Root .env already exists. Existing values were preserved.')
else:
    values = (root / '.env.example').read_text()
    replacements = {
        'replace-with-generated-password': secrets.token_urlsafe(24),
        'replace-with-a-long-random-secret': secrets.token_urlsafe(48),
        'replace-with-a-fernet-key': base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(),
        'replace-with-a-strong-password': secrets.token_urlsafe(18),
    }
    for placeholder, value in replacements.items():
        values = values.replace(placeholder, value)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, 'w') as output:
        output.write(values)
    print('Created root .env with generated secrets and initial login credentials.')
