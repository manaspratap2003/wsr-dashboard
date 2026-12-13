# 5Flow frontend

The default runtime is Docker Compose from the project root. The frontend image builds React/TypeScript with Vite and serves the result through Nginx on localhost port 7777. Nginx proxies `/api` to FastAPI on the internal Compose network.

There is one `.env` at the project root. Local Vite uses that root directory for environment loading and reads `API_PROXY_TARGET` for its development proxy. Browser requests use relative API paths. Backend credentials are excluded from images and are never supplied to the frontend container.

The horizontal flow is Overview, API status, Workstreams, Review and Presentation. API status refreshes saved status and progress metadata. Check APIs performs explicit connectivity checks, while Pull data explicitly imports reporting records.

For hot reload, stop the frontend container and run `npm run dev` here while the containerized backend remains running. `npm run build` checks TypeScript and creates `dist/`.
