# Docker Compose Quick Start

## Prerequisites
- Docker Desktop or Docker Engine 20.10+
- Docker Compose v2+

## Setup (First Time)

```bash
# 1. Create .env file from template
cp .env.docker .env

# 2. Edit .env with your actual credentials
#    CRITICAL: Change these values!
#    - POSTGRES_PASSWORD
#    - JWT_SECRET_KEY (min 32 chars)
#    - NEXT_PUBLIC_SUPABASE_URL
#    - NEXT_PUBLIC_SUPABASE_ANON_KEY
#    - SUPABASE_SERVICE_ROLE_KEY

# 3. Start all services
docker-compose -f docker-compose.dev.yml up
```

## Verify Everything Works

```bash
# Check services are healthy
docker-compose -f docker-compose.dev.yml ps

# Test backend
curl http://localhost:8001/health
# Expected: {"status":"ok"}

# Test frontend
curl -I http://localhost:3001
# Expected: HTTP/1.1 200 OK
```

## Daily Development

```bash
# Start services (detached mode)
docker-compose -f docker-compose.dev.yml up -d

# View logs
docker-compose -f docker-compose.dev.yml logs -f

# View logs for specific service
docker-compose -f docker-compose.dev.yml logs -f backend

# Stop services (keeps data)
docker-compose -f docker-compose.dev.yml down

# Stop and remove ALL data (fresh start)
docker-compose -f docker-compose.dev.yml down -v
```

## Ports

- **Frontend (Next.js):** http://localhost:3001
- **Backend (FastAPI):** http://localhost:8001
  - API Docs: http://localhost:8001/docs
  - Health Check: http://localhost:8001/health
- **PostgreSQL:** localhost:5432

## Hot Reload

Both backend and frontend support hot reload:
- Edit `code/backend/src/app/**/*.py` → Backend auto-reloads
- Edit any frontend file → Next.js auto-reloads

## Database Access

```bash
# Connect to PostgreSQL
docker-compose -f docker-compose.dev.yml exec postgres psql -U guild_hall -d guild_hall

# Run migrations
docker-compose -f docker-compose.dev.yml exec backend alembic upgrade head
```

## Troubleshooting

**Backend won't start?**
```bash
docker-compose -f docker-compose.dev.yml logs backend
# Common issues:
# - Missing .env file
# - Wrong DATABASE_URL (should use @postgres:5432, not @localhost)
# - Missing JWT_SECRET_KEY
```

**Frontend won't start?**
```bash
docker-compose -f docker-compose.dev.yml logs frontend
# Common issues:
# - Missing Supabase credentials in .env
# - npm install failed
```

**Database connection refused?**
- Check `.env` has correct POSTGRES_* values
- Ensure DATABASE_URL uses `@postgres:5432` not `@localhost:5432`
- Wait for postgres to become healthy: `docker-compose ps`

## Full Documentation

See `docs/docker-setup.md` for:
- Architecture details
- Adding Redis/Worker services
- Production considerations
- Advanced troubleshooting
