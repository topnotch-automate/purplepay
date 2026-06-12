# PurplePay

Ghana-local digital product store. Customers pay via person-to-person MoMo transfer with a reference code; PurplePay verifies payment by reading forwarded MoMo SMS messages and delivers downloads automatically.

## How it works

1. Customer selects a mini-book or audio course and enters their phone number.
2. PurplePay generates a unique reference code (e.g. `PP-A7K9M2`) and shows MoMo payment instructions.
3. Customer sends the exact amount to your MoMo number with that reference.
4. Your Android phone forwards the MoMo SMS to PurplePay's webhook.
5. PurplePay parses the SMS, matches reference + amount (+ phone if strict mode is on), and unlocks the download.
6. Customer clicks **I've Paid** or visits **Check Order** to see status; download link is also sent via SMS/WhatsApp.

## Quick start (development)

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
copy .env.example .env          # Edit with your MoMo number and secrets
uvicorn app.main:app --reload
```

Open http://localhost:8000

Admin dashboard: http://localhost:8000/admin/orders (user: `admin`, password from `ADMIN_PASSWORD`)

## Environment variables

Copy `.env.example` to `.env` and configure:

| Variable | Description |
|----------|-------------|
| `DATABASE_URL` | SQLite or PostgreSQL connection string |
| `MOMO_MERCHANT_NUMBER` | Your MoMo number customers send money to |
| `MOMO_MERCHANT_NAME` | Display name on payment page |
| `WEBHOOK_SECRET` | Shared secret for SMS forwarder webhook |
| `AFRICASTALKING_API_KEY` | For outbound SMS confirmations |
| `AFRICASTALKING_USERNAME` | Africa's Talking username |
| `ADMIN_PASSWORD` | Admin dashboard password |
| `BASE_URL` | Public URL of your site |
| `WHATSAPP_ACCESS_TOKEN` | Meta WhatsApp Cloud API token (optional) |
| `WHATSAPP_PHONE_NUMBER_ID` | WhatsApp phone number ID (optional) |
| `STRICT_PHONE_MATCH` | Set `true` to require MoMo sender phone matches checkout phone (default: `false`) |

## Android SMS Forwarder setup

Install **SMS Forwarder** (or similar) on the phone that receives MoMo payments:

1. **Filter sender**: `MobileMoney` (MTN Ghana)
2. **Filter content**: messages containing `Payment received` or `Reference:`
3. **Webhook URL**: `https://your-domain.com/webhooks/sms`
4. **Method**: POST
5. **Header**: `X-PurplePay-Secret: <your WEBHOOK_SECRET>`
6. **Body** (JSON):
   ```json
   {
     "from": "MobileMoney",
     "body": "{{sms_body}}",
     "timestamp": "{{timestamp}}"
   }
   ```

Keep the phone on Wi-Fi, plugged in, with battery optimization disabled for the forwarder app.

### Local testing with ngrok

```bash
ngrok http 8000
```

Set `BASE_URL` to your ngrok URL and point the SMS forwarder webhook there.

## Production deployment

```bash
docker compose up -d
```

For HTTPS with Caddy:

```bash
docker compose --profile production up -d
```

Edit `Caddyfile` with your domain before starting.

## Project structure

```
app/
  api/          # Routes: products, orders, webhooks, downloads, admin
  models/       # SQLAlchemy models
  services/     # SMS parser, payment matcher, notifier
  templates/    # Jinja2 + HTMX pages
storage/products/  # Digital files (not served publicly)
tests/          # Parser and matcher tests
```

## API endpoints

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/` | Product catalog |
| GET | `/products/{slug}` | Product detail |
| POST | `/orders/form` | Create order (checkout form) |
| GET | `/orders/check` | Look up order by phone + reference |
| POST | `/orders/check` | Submit phone + reference lookup |
| GET | `/orders/{ref}/pay` | Payment instructions |
| GET | `/orders/{ref}/status` | HTMX status partial |
| POST | `/webhooks/sms` | Receive forwarded MoMo SMS |
| GET | `/download/{token}` | Secure file download |
| GET | `/admin/orders` | Admin dashboard |

## Testing

```bash
pytest tests/ -v
```

Before going live, test with a real GHS 1 MoMo transfer using a generated reference code.

## Security notes

- Never commit `.env` or product files with sensitive content.
- Use HTTPS in production (required for webhook).
- Change `ADMIN_PASSWORD` and `WEBHOOK_SECRET` from defaults.
- Download links expire after 72 hours (configurable).
- Orders lock after 3 failed verification attempts.
