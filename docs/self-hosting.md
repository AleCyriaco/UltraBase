# Self-Hosting UltraBase

## Requirements

- Docker 24+ and Docker Compose v2
- 4 GB RAM minimum (8 GB recommended)
- 20 GB disk space

## Quick Start

```bash
git clone https://github.com/your-org/UltraBase.git
cd UltraBase

# Configure environment
cp .env.example .env
# Edit .env — change all passwords and secrets!

# Start everything
make dev

# Or in detached mode
make dev-d
```

## Services

After startup, the following services are available:

| Service | Port | Description |
|---------|------|-------------|
| Kong | 8000 | API Gateway (main entry point) |
| Next.js | 3000 | Dashboard |
| FastAPI | 8001 | Application API (direct) |
| PostgreSQL | 5432 | Database |

## Stopping

```bash
make down
```

## Viewing Logs

```bash
make logs
```

## Database Migrations

```bash
make migrate          # Apply pending migrations
make migrate-new MSG="add users table"  # Create new migration
```

## Production Deployment

For production, you should:

1. Change all default passwords in `.env`
2. Set `API_ENV=production`
3. Configure a reverse proxy (Caddy/Nginx) with TLS
4. Set up database backups
5. Pin image versions in `docker-compose.yml`
