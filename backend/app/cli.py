"""Local account management. Passwords are read privately through getpass."""
import argparse
import getpass

from pydantic import EmailStr, TypeAdapter
from sqlalchemy import delete, select

from .config import get_settings
from .database import database
from .models import AuthSession, User
from .security import passwords


def main():
    parser = argparse.ArgumentParser(description='Manage equal-access workspace accounts')
    parser.add_argument('action', choices=['create-user', 'set-password'])
    parser.add_argument('--email', required=True)
    parser.add_argument('--name', default='Report owner')
    args = parser.parse_args()
    email = str(TypeAdapter(EmailStr).validate_python(args.email)).lower()
    password = getpass.getpass('Password (at least 12 characters): ')
    if len(password) < 12 or password != getpass.getpass('Confirm password: '):
        parser.error('Use a matching password with at least 12 characters.')
    engine, factory = database(get_settings())
    with factory() as db:
        user = db.scalar(select(User).where(User.email == email))
        if args.action == 'create-user':
            if user:
                parser.error('This email already has an account.')
            user = User(email=email, name=args.name[:100])
            db.add(user)
        elif not user:
            parser.error('Account not found.')
        user.password_hash = passwords.hash(password)
        db.flush()
        db.execute(delete(AuthSession).where(AuthSession.user_id == user.id))
        db.commit()
    engine.dispose()
    print('Account saved. Existing sessions for this account were revoked.')


if __name__ == '__main__':
    main()
