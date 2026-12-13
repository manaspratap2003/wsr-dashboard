"""Recover interrupted operations and preview cleanup of unreferenced report files."""
import argparse
import shutil
import time
from datetime import datetime, timezone
from sqlalchemy import delete, select, update
from .config import get_settings
from .database import database
from .models import AuthSession, LoginAttempt, PullRun, SavedReport


def recover_stale_operations(db, settings):
    now = time.time()
    db.execute(update(PullRun).where(PullRun.active_key == 'workspace', PullRun.started_at < now - settings.pull_timeout_seconds - 30).values(active_key=None, status='failed', phase='failed', finished_at=now, results=[{'error': 'Previous pull was interrupted. Start a new pull.'}]))
    cutoff = datetime.fromtimestamp(now - 150, timezone.utc).isoformat()
    db.execute(update(SavedReport).where(SavedReport.status == 'creating', SavedReport.created_at < cutoff).values(status='failed'))
    db.commit()


def cleanup_candidates(db, storage, days):
    protected = {f'{report.id}.pptx' for report in db.scalars(select(SavedReport).where(SavedReport.status == 'ready'))}
    cutoff = time.time() - days * 86400
    if not storage.exists():
        return []
    return [path for path in storage.iterdir() if not path.is_symlink() and path.name not in protected and path.stat().st_mtime < cutoff and (path.suffix == '.pptx' or (path.is_dir() and path.name.startswith('tmp')))]


def main():
    parser = argparse.ArgumentParser(description='Preview cleanup of orphaned report artifacts; ready reports are protected.')
    parser.add_argument('--apply', action='store_true', help='Apply cleanup. The default is a dry run.')
    parser.add_argument('--older-than-days', type=int, default=30)
    args = parser.parse_args()
    if args.older_than_days < 1:
        parser.error('Use at least one day of retention.')
    settings = get_settings()
    engine, factory = database(settings)
    with factory() as db:
        candidates = cleanup_candidates(db, settings.storage_path, args.older_than_days)
        for path in candidates:
            print(('Removing ' if args.apply else 'Would remove ') + path.name)
            if args.apply:
                if path.is_dir():
                    shutil.rmtree(path)
                else:
                    path.unlink()
        if args.apply:
            recover_stale_operations(db, settings)
            db.execute(delete(AuthSession).where(AuthSession.expires_at < time.time()))
            db.execute(delete(LoginAttempt).where(LoginAttempt.created_at < time.time() - 3600))
            db.commit()
    engine.dispose()
    print(f'{len(candidates)} unreferenced artifact(s). ' + ('Cleanup applied.' if args.apply else 'Dry run only.'))


if __name__ == '__main__':
    main()
