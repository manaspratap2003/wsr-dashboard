# Folder structure review

The current frontend/backend split suits this application. Keep one repository and separate build/runtime dependencies for each service. FastAPI's documented pattern groups routes in importable Python modules and attaches them through routers, which matches `backend/app/routes`. Services and adapters provide clear boundaries for report calculations and external APIs. [FastAPI guidance](https://fastapi.tiangolo.com/tutorial/bigger-applications/)

## Current responsibilities

- `compose.yaml` defines the frontend, backend and PostgreSQL services, health dependencies and persistent volumes.
- `.env` is the single private configuration file. `.env.example` documents its keys. Docker Compose reads the root file automatically, and FastAPI and local Vite use that same location. The frontend container receives only its proxy settings. [Compose environment interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/), [Vite environment directory](https://vite.dev/config/shared-options.html#envdir)
- `frontend/src/pages` owns the five application screens and sign-in. `components` contains reusable controls. `lib` owns API requests, state and appearance. `types` holds the frontend contracts.
- `frontend/docker` owns the Nginx configuration for static assets and the same-origin API proxy. Its Dockerfile builds the UI first and copies only the resulting assets to Nginx. [Docker multi-stage builds](https://docs.docker.com/build/building/multi-stage/)
- `backend/app/routes` owns HTTP contracts and authentication dependencies. `services` owns pulls, health status, metric calculations and the report document. `connectors` owns provider-specific behavior.
- `backend/renderer` is a small Node package used by FastAPI to render PowerPoint files. It has its own package lock and dependencies. Backend images can generate presentations independently of frontend dependencies.
- `backend/alembic` versions schema changes. `backend/tests` verifies behavior against an isolated PostgreSQL test database.
- `scripts` contains root configuration setup and the Docker launcher. `docs` contains integration and project status information.

## Cleanup completed

Removed the obsolete root Node proxy and standalone public UI. Consolidated service-specific environment files into the root file while preserving existing secrets and saved connection settings. Separated the renderer dependency from the frontend package. Ignored build output, virtual environments, package caches, local report artifacts and backups. Added bounded container logs and safe orphan-artifact cleanup.

## Growth points

The state provider combines session restoration, draft saving and report actions. It works at the current size. Split those into focused hooks when additional programs or major editing features arrive. Keep new status styling with its feature when undertaking a broader style refactor. Generate frontend types from the OpenAPI schema after the external source contracts stabilize, to reduce manual type drift.

The JSON report snapshots preserve exact historical exports. If ticket-level search or large historical analytics becomes a requirement, add normalized ticket and event tables alongside those snapshots. Choose that change from measured volume and query needs.
