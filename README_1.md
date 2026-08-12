# Email Validation API

Validate emails: syntax, MX records, disposable & role detection, deliverability score.

## Endpoints
- `GET /validate?email=test@gmail.com` → full report
- `POST /validate` with `{"email":"..."}`
- `POST /validate/batch` with `{"emails":[...]}` (max 100)
- `GET /health` → health check

## Response fields
`syntax`, `mx_found`, `mx_records`, `disposable`, `role_based`, `free_provider`, `score` (0-100), `result` (deliverable|risky|undeliverable)

## Run locally
```
pip install -r requirements.txt
python email_api.py
```

## Deploy (Render)
- Build: `pip install -r requirements.txt`
- Start: `gunicorn email_api:app`
- Env var `RAPIDAPI_PROXY_SECRET` = value from RapidAPI (blocks bypass)
