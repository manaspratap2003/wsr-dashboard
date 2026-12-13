from contextlib import asynccontextmanager

from alembic import command
from alembic.config import Config
from authlib.integrations.starlette_client import OAuth
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from starlette.middleware.sessions import SessionMiddleware

from .config import BACKEND_ROOT, Settings, get_settings
from .connectors.registry import build_registry
from .database import database
from .routes import auth, reports, workspace, status, azure, boards
from .security import passwords
from .maintenance import recover_stale_operations
from .services.workspace import bootstrap


def create_app(settings: Settings | None = None, *, migrate=True):
    settings = settings or get_settings()
    engine, db = database(settings)

    @asynccontextmanager
    async def lifespan(app):
        if migrate:
            config = Config(str(BACKEND_ROOT / 'alembic.ini'))
            config.set_main_option('script_location', str(BACKEND_ROOT / 'alembic'))
            config.set_main_option('sqlalchemy.url', settings.database_url.replace('%', '%%'))
            command.upgrade(config, 'head')
        with db() as session:
            bootstrap(session, settings, passwords.hash)
            recover_stale_operations(session, settings)
        yield
        engine.dispose()

    app = FastAPI(title='5Flow WSR API', version='1.0.0', lifespan=lifespan)
    app.state.settings = settings
    app.state.engine = engine
    app.state.db = db
    app.state.connectors = build_registry()
    app.state.oauth = OAuth()
    if settings.sso_enabled:
        app.state.oauth.register(name='company', server_metadata_url=settings.oidc_issuer.rstrip('/') + '/.well-known/openid-configuration', client_id=settings.oidc_client_id, client_secret=settings.oidc_client_secret, client_kwargs={'scope': 'openid email profile', 'code_challenge_method': 'S256'})
    app.add_middleware(SessionMiddleware, secret_key=settings.session_secret, session_cookie='wsr_oidc', https_only=settings.cookie_secure, same_site='lax', max_age=600)

    @app.middleware('http')
    async def request_boundary(request: Request, call_next):
        if request.method not in {'GET', 'HEAD', 'OPTIONS'}:
            origin = request.headers.get('origin')
            if origin and origin not in settings.allowed_origins:
                return JSONResponse({'detail': 'This request origin is not allowed.'}, status_code=403)
        response = await call_next(request)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, error):
        # Pydantic error inputs may contain a submitted credential.
        details = [{'loc': list(item['loc']), 'msg': item['msg'], 'type': item['type']} for item in error.errors()]
        return JSONResponse({'detail': details}, status_code=422)

    @app.get('/api/health', tags=['Health'])
    def health():
        with engine.connect() as connection:
            connection.execute(text('SELECT 1'))
        return {'status': 'ok', 'database': 'postgresql'}

    app.include_router(auth.router, prefix='/api')
    app.include_router(workspace.router, prefix='/api')
    app.include_router(status.router, prefix='/api')
    app.include_router(azure.router, prefix='/api')
    app.include_router(reports.router, prefix='/api')
    app.include_router(boards.router, prefix='/api')
    return app


app = create_app()
