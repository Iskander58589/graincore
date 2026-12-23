# Graincore website

## Run locally

```powershell
cd "C:\Users\ASUS\САЙТ АМИР"
py -m pip install -r requirements.txt
$env:RESEND_API_KEY="re_..."
$env:RESEND_FROM="Graincore <website@verified-domain.example>"
$env:CONTACT_RECIPIENT="graincore@gmail.com"
py server.py
```

Open `http://localhost:8080`.

For persistent environment variables on Windows, configure them in the hosting platform or create a process-start script; do not commit real secrets.

## Resend setup

1. Create a Resend account and API key.
2. Add and verify the sender domain in Resend DNS (DKIM/SPF records).
3. Set `RESEND_FROM` to an address on that verified domain, for example `Graincore <website@graincore.example>`.
4. Set `RESEND_API_KEY` only in the server environment.
5. Set `CONTACT_RECIPIENT=graincore@gmail.com`.

During Resend testing mode, provider restrictions may allow sending only to the account owner's verified address. Production sending to arbitrary recipients requires the account/provider domain setup and plan to permit it.

`onboarding@resend.dev` is not appropriate for a production corporate sender; use a verified domain.

## Optional Turnstile

Create a Cloudflare Turnstile widget, set `TURNSTILE_SITE_KEY` and `TURNSTILE_SECRET` in the server environment, and restart. The public site key is exposed only as normal frontend configuration; the secret remains server-side.

## Security behavior

- Server-side field validation and length limits.
- In-memory IP rate limiting (configure with `CONTACT_RATE_LIMIT` and `CONTACT_RATE_WINDOW`).
- Honeypot field.
- Optional Cloudflare Turnstile.
- API key is never included in frontend code.

For production across multiple instances or restarts, replace the in-memory limiter with Redis or the hosting provider's rate limiting.
"# graincore" 
