# The Blue Moon — Deployment Guide

## Production architecture

```text
Browser
   |
   v
FastAPI application
   |
   +---- Supabase Auth
   |
   +---- Supabase PostgreSQL
```

The frontend is served by FastAPI.

## Render deployment

Create a Python web service and connect the repository.

### Build command

A typical build command is:

```bash
pip install -r backend/requirements.txt
```

### Start command

Run from the repository root:

```bash
uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT
```

If the deployment configuration uses `backend` as its working directory, use:

```bash
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

Use the command that matches the selected service root.

## Environment variables

Configure production values in the hosting provider:

```env
SUPABASE_URL=
SUPABASE_ANON_KEY=
SUPABASE_SERVICE_ROLE_KEY=
DATABASE_URL=
BUSINESS_PAN_NUMBER=10000000005
```

Never commit production secrets.
The PAN number is shown on printed invoices and can be overridden with the `BUSINESS_PAN_NUMBER` environment variable.

## Database connection

The backend can use the Supabase Transaction Pooler. The SQLAlchemy URL should use the PostgreSQL driver format:

```text
postgresql+psycopg2://...
```

Make sure the connection settings match the pooler configuration provided by Supabase.

## Production checklist

- [ ] Production Supabase project configured
- [ ] Database migrations applied
- [ ] Environment variables configured
- [ ] Service-role key kept server-side
- [ ] Debug/reload disabled
- [ ] HTTPS enabled by hosting provider
- [ ] CORS configured for the actual deployment
- [ ] Admin account secured
- [ ] Demo/seed credentials removed or changed
- [ ] Application tested after deployment
- [ ] Database backups/retention configured according to business needs

## Important

The free tier of some hosting providers may suspend or sleep inactive services. This is a hosting-provider behavior, not an application requirement. Choose a suitable production plan if continuous availability is required.

### Scheduled Render health check

The GitHub Actions workflow at `.github/workflows/keep-render-awake.yml` requests the production health endpoint every 10 minutes. This can reduce idle sleeping on Render's free tier. GitHub Actions must be enabled for the repository, and scheduled runs can be delayed or disabled by GitHub, so this is best-effort and does not guarantee continuous availability. Use a paid Render instance when uninterrupted service is required.
