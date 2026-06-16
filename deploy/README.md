# Production Deployment Template

This folder is a deployment scaffold, not a secret store.

Use `deploy/.env.production.example` as the contract for your platform secrets. In production, values should come from a secret manager or platform environment variables, not a committed `.env.production` file.

Minimum production controls:

- HTTPS and secure cookies.
- Managed Postgres with backups.
- Exact CORS origins.
- Long random admin tokens with rotation.
- Central logs and metrics.
- Edge WAF/rate limiting.
- AI budget caps and provider fallback.
- Scheduled source freshness checks.
- Queue recovery for stale `generation_jobs`.
- Run API and worker as separate services; API should enqueue, worker should claim and process jobs.
- Keep `ABOARD_LIVE_FLIGHTS=0` unless the deployment accepts the operational risk of scraping Google Flights. The adapter falls back cleanly when upstream changes or times out.
- Build the frontend image with the intended `NEXT_PUBLIC_API_BASE_URL`; the local Dockerfile uses this build argument for the Next.js `/api/*` proxy.
- Runtime manifest checks after every deployment.
- CI gates for tests, build, compose config, and AI safety evals.

Example smoke command:

```bash
docker compose -f deploy/docker-compose.prod.yml config
```

The rendered config expands env values. Do not attach its output to public logs or issues when `.env.production` contains secrets.
