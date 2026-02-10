# Docker Compose Development Environment

This document describes the Docker Compose setup for local development of Guild Hall.

## Architecture

The development environment consists of three services:

1. **postgres** - PostgreSQL 15 database
2. **backend** - FastAPI Python backend (port 8001)
3. **frontend** - Next.js React frontend (port 3001)

## Prerequisites

- Docker Engine 20.10+ or Docker Desktop
- Docker Compose v2+
- `.env` file with required environment variables (see `.env.docker` template)

## Quick Start

### 1. Create Environment File

Copy the template and fill in your values:

```bash
cp .env.docker .env
# Edit .env with your actual Supabase credentials and secrets
```

**Critical Variables:**
- `POSTGRES_PASSWORD` - Database password (change from default!)
- `JWT_SECRET_KEY` - Must be at least 32 characters, cryptographically random
- `NEXT_PUBLIC_SUPABASE_URL` - Your Supabase project URL
- `NEXT_PUBLIC_SUPABASE_ANON_KEY` - Supabase anonymous key
- `SUPABASE_SERVICE_ROLE_KEY` - Supabase service role key

### 2. Start Services

```bash
docker-compose -f docker-compose.dev.yml up
```

Or run in detached mode:

```bash
docker-compose -f docker-compose.dev.yml up -d
```

### 3. Verify Services

Check all services are healthy:

```bash
docker-compose -f docker-compose.dev.yml ps
```

Expected output:
```
NAME                    STATUS                PORTS
guild-hall-backend      Up (healthy)          0.0.0.0:8001->8001/tcp
guild-hall-frontend     Up (healthy)          0.0.0.0:3001->3001/tcp
guild-hall-postgres     Up (healthy)          0.0.0.0:5432->5432/tcp
```

Test endpoints:
```bash
# Backend health check
curl http://localhost:8001/health
# Expected: {"status":"ok"}

# Frontend
curl http://localhost:3001
# Expected: HTML content
```

## Hot Reload Development

Both backend and frontend support hot reload:

### Backend (FastAPI)
- Source code is mounted at `./code/backend/src:/app/src:ro`
- Uvicorn watches for changes and auto-reloads
- Edit `code/backend/src/app/**/*.py` to see changes instantly

### Frontend (Next.js)
- Project root is mounted at `./:/app`
- Next.js dev server watches for changes
- Edit any file in `src/`, `app/`, `components/`, etc.

## Database Management

### Access PostgreSQL

Connect using psql:
```bash
docker-compose -f docker-compose.dev.yml exec postgres psql -U guild_hall -d guild_hall
```

Or use any PostgreSQL client with:
- **Host:** localhost
- **Port:** 5432
- **User:** guild_hall (or value from `.env`)
- **Password:** (value from `.env`)
- **Database:** guild_hall

### Run Migrations

```bash
# Enter backend container
docker-compose -f docker-compose.dev.yml exec backend bash

# Run Alembic migrations
alembic upgrade head
```

### Data Persistence

Database data is stored in the `postgres-data` Docker volume and persists across container restarts.

To reset the database:
```bash
docker-compose -f docker-compose.dev.yml down -v
docker-compose -f docker-compose.dev.yml up
```

## Service Dependencies

Services start in this order with health checks:

1. **postgres** - Starts first, health check: `pg_isready`
2. **backend** - Waits for postgres healthy, health check: `curl /health`
3. **frontend** - Starts independently, health check: `wget /`

The `depends_on` configuration ensures backend doesn't attempt database connections until PostgreSQL is ready.

## Logs

View logs for all services:
```bash
docker-compose -f docker-compose.dev.yml logs -f
```

View logs for specific service:
```bash
docker-compose -f docker-compose.dev.yml logs -f backend
docker-compose -f docker-compose.dev.yml logs -f frontend
docker-compose -f docker-compose.dev.yml logs -f postgres
```

## Stopping Services

Stop services (keeps data):
```bash
docker-compose -f docker-compose.dev.yml down
```

Stop and remove volumes (deletes database data):
```bash
docker-compose -f docker-compose.dev.yml down -v
```

## Troubleshooting

### Backend fails to start

**Symptom:** Backend exits immediately or health check fails

**Possible causes:**
1. Database URL incorrect - Check `.env` has correct `POSTGRES_*` values
2. Database not ready - Wait for postgres to show "healthy" status
3. Missing JWT_SECRET_KEY - Check `.env` file

**Debug:**
```bash
docker-compose -f docker-compose.dev.yml logs backend
```

### Frontend fails to start

**Symptom:** Frontend exits or doesn't respond

**Possible causes:**
1. Missing Supabase credentials - Check `NEXT_PUBLIC_SUPABASE_*` in `.env`
2. npm install failed - Check for network issues

**Debug:**
```bash
docker-compose -f docker-compose.dev.yml logs frontend
```

### Hot reload not working

**Symptom:** Code changes don't trigger reload

**Possible causes:**
1. File watcher limits (Linux) - Increase inotify limits
2. Volume mount permissions - Check Docker Desktop file sharing settings

**Fix for Linux:**
```bash
echo fs.inotify.max_user_watches=524288 | sudo tee -a /etc/sysctl.conf && sudo sysctl -p
```

### Database connection refused

**Symptom:** Backend logs show "connection refused to localhost:5432"

**Cause:** DATABASE_URL uses "localhost" instead of Docker service name

**Fix:** Ensure `DATABASE_URL` in docker-compose.dev.yml uses `@postgres:5432`, not `@localhost:5432`

## Extending the Setup

### Adding Redis

To add Redis for caching/background jobs:

```yaml
redis:
  image: redis:7-alpine
  container_name: guild-hall-redis
  ports:
    - "6379:6379"
  healthcheck:
    test: ["CMD", "redis-cli", "ping"]
    interval: 10s
    timeout: 5s
    retries: 5
  networks:
    - guild-hall-network
```

Then add to backend environment:
```yaml
REDIS_URL: redis://redis:6379/0
```

### Adding Background Worker

Create a worker service that uses the same backend image:

```yaml
worker:
  build:
    context: ./code/backend
    dockerfile: Dockerfile
  container_name: guild-hall-worker
  environment:
    # Same env vars as backend
  depends_on:
    postgres:
      condition: service_healthy
    redis:
      condition: service_healthy
  command: ["python", "-m", "app.worker"]
  networks:
    - guild-hall-network
```

## Production Considerations

This `docker-compose.dev.yml` is for **development only**. For production:

1. **Remove volume mounts** - Bake code into images
2. **Disable hot reload** - Use production ASGI server (gunicorn)
3. **Use secrets management** - Don't use `.env` file
4. **Enable TLS** - Add nginx reverse proxy with SSL
5. **Resource limits** - Add CPU/memory limits
6. **Health checks** - Tune intervals for production load
7. **Logging** - Use structured logging to external service
8. **Backups** - Implement PostgreSQL backup strategy

## File Structure

```
project-root/
├── docker-compose.dev.yml          # This file
├── .env                             # Environment variables (gitignored)
├── .env.docker                      # Template for .env
├── code/
│   └── backend/
│       ├── Dockerfile               # Backend container image
│       ├── .dockerignore            # Files excluded from build
│       ├── requirements.txt         # Python dependencies
│       └── src/                     # Source code (mounted for hot reload)
├── src/                             # Next.js frontend (mounted)
├── app/                             # Next.js app directory (mounted)
└── docs/
    └── docker-setup.md              # This document
```

## Health Check Details

### Postgres
- **Test:** `pg_isready -U guild_hall`
- **Interval:** 10s
- **Timeout:** 5s
- **Retries:** 5
- **Start period:** 10s

### Backend
- **Test:** `curl -f http://localhost:8001/health`
- **Interval:** 30s
- **Timeout:** 10s
- **Retries:** 3
- **Start period:** 40s (allows for pip install if needed)

### Frontend
- **Test:** `wget --spider http://localhost:3001`
- **Interval:** 30s
- **Timeout:** 10s
- **Retries:** 3
- **Start period:** 60s (allows for npm install)

## Network

All services communicate via the `guild-hall-network` bridge network. Services can reference each other by service name:

- Backend → Database: `postgresql+asyncpg://user:pass@postgres:5432/guild_hall`
- Frontend → Backend: `http://backend:8001/api/v1/...`

External access via published ports:
- Frontend: http://localhost:3001
- Backend: http://localhost:8001
- PostgreSQL: localhost:5432
