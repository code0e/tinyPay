# tinyPay

tinyPay is a lightweight payment application for simple, low-value payments in Nigeria. Customers can pay small amounts with a debit card or bank transfer through Paystack.

This repository is a monorepo:

```text
tinyPay/
  backend/    Django + Django REST Framework + PostgreSQL
  frontend/   React + TypeScript + Vite + Tailwind CSS
```

Phase 1 is the project foundation. Phase 2 is the frontend checkout UI. Phase 3 is the backend transaction foundation. Phase 4 connects checkout to `POST /api/payments/transactions/`. Phase 5A initializes Paystack test-mode checkout. Phase 5B verifies payments with Paystack. Phase 6 processes signed Paystack webhooks. Phase 7 is on-device checkout history (references only) and transaction details.

## Prerequisites

- Python 3.12
- Node.js 20+
- PostgreSQL 14+ (a local PostgreSQL 18 install is expected on this machine)
- A PostgreSQL database named `tinypay`

## Backend setup

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Edit `backend/.env` with your PostgreSQL credentials, then:

```powershell
python manage.py migrate
python manage.py runserver
```

The API health endpoint is `http://127.0.0.1:8000/api/health/`.  
API schema (drf-spectacular) is available at `http://127.0.0.1:8000/api/schema/`.  
Swagger UI is at `http://127.0.0.1:8000/api/docs/`.

## Frontend setup

```powershell
cd frontend
npm install
npm run dev
```

Copy `frontend/.env.example` to `frontend/.env`. For local development keep:

```text
VITE_API_BASE_URL=/api
```

Vite (both `npm run dev` and `npm run preview`) proxies `/api` to `http://127.0.0.1:8000`. Open the app at `http://127.0.0.1:5173`. Restart Vite after changing `.env` or `vite.config.ts`.

If amounts fail to load with a network error, confirm Django is serving `http://127.0.0.1:8000/api/health/` and that you are not using a stale preview origin that is missing from CORS (for example an old `4173` session without the proxy).

```powershell
npm run build
```

## Configurable payment amounts

Allowed checkout amounts are configured once in `TINYPAY_AMOUNTS_KOBO` (kobo). The health endpoint and transaction validation both read that setting through `payments.amounts.get_allowed_amounts()`.

Default amounts:

- 2000 (₦20)
- 3000 (₦30)
- 5000 (₦50)
- 9000 (₦90)
- 10000 (₦100)

The backend rejects any other `amount_kobo`. Do not duplicate this list in the frontend or in multiple backend modules.

## Transaction model

`payments.Transaction` stores checkout attempts. Clients cannot set protected fields.

| Field | Notes |
| --- | --- |
| `id` | UUID primary key (internal transaction ID) |
| `reference` | Unique server-generated `TNY_` + 32 hex characters |
| `customer_name` | Required |
| `customer_email` | Required |
| `customer_phone` | Optional |
| `amount_kobo` | Positive integer, must match configuration |
| `currency` | Always `NGN` |
| `payment_method` | `CARD` or `BANK_TRANSFER` |
| `status` | `PENDING`, `SUCCESS`, `FAILED`, `CANCELLED` |
| `provider` | `paystack` |
| `provider_reference` | Nullable, unique when set |
| `provider_access_code` | Paystack access code after initialize; not exposed to the API |
| `metadata` | Non-sensitive JSON |
| `initialized_at` | Set when Paystack checkout is first started |
| `verified_at` | Set when Paystack verification confirms SUCCESS |
| `created_at` / `updated_at` | Timestamps |

New transactions are always `PENDING`. `SUCCESS` is set only after Paystack verification passes integrity checks.

## Payment API

Configured amounts remain on `GET /api/health/` (`amounts_kobo`). There is no duplicate amounts endpoint.

### Create transaction

`POST /api/payments/transactions/`

Request:

```json
{
  "name": "Adaeze Okonkwo",
  "email": "adaeze@email.com",
  "phone": "08031234567",
  "amount_kobo": 5000,
  "payment_method": "CARD"
}
```

`phone` is optional. `payment_method` accepts `CARD`, `BANK_TRANSFER`, and the lowercase aliases `card` and `bank_transfer`. Canonical stored values are `CARD` and `BANK_TRANSFER`.

Rejected if the client sends `status`, `reference`, `provider_reference`, or other protected fields.

Response `201`:

```json
{
  "id": "3f1c0a6e-2c3a-4d5b-9f11-8a0b1c2d3e4f",
  "reference": "TNY_ab12cd34ef567890ab12cd34ef567890",
  "customer_name": "Adaeze Okonkwo",
  "customer_email": "adaeze@email.com",
  "customer_phone": "08031234567",
  "amount_kobo": 5000,
  "currency": "NGN",
  "payment_method": "CARD",
  "status": "PENDING",
  "created_at": "2026-11-28T10:00:00+01:00"
}
```

### Retrieve transaction

`GET /api/payments/transactions/{reference}/`

Returns the same safe fields. Unknown references return `404`. This endpoint is read-only.

### Manual checks

With the Django server running:

```powershell
curl http://127.0.0.1:8000/api/health/
curl -X POST http://127.0.0.1:8000/api/payments/transactions/ `
  -H "Content-Type: application/json" `
  -d "{\"name\":\"Adaeze Okonkwo\",\"email\":\"adaeze@email.com\",\"amount_kobo\":5000,\"payment_method\":\"CARD\"}"
```

Then `GET` the returned `reference`.

### Initialize Paystack checkout

`POST /api/payments/transactions/{reference}/initialize/`

No request body. Amount, email, currency, and reference come from the stored transaction.

Response `200`:

```json
{
  "reference": "TNY_ab12cd34ef567890ab12cd34ef567890",
  "authorization_url": "https://checkout.paystack.com/abc123xyz",
  "status": "PENDING"
}
```

The checkout **Proceed to payment** button calls this endpoint, then redirects to the returned `authorization_url`. The frontend never builds a Paystack URL or uses the secret key.

Paystack request fields:

- `email`, `amount`, `currency`, `reference` from the database
- `metadata.tinypay_transaction_id` (internal UUID only)
- `channels`: `["card"]` or `["bank_transfer"]` as a checkout hint
- `callback_url`: `PAYSTACK_CALLBACK_URL` (defaults to `{TINYPAY_FRONTEND_ORIGIN}/payment/return`)

This is a hint only. Paystack dashboard settings can still offer other channels.

### Verify payment

`POST /api/payments/transactions/{reference}/verify/`

No request body. Django verifies the stored reference with Paystack `GET /transaction/verify/{reference}`.

Response `200`:

```json
{
  "reference": "TNY_ab12cd34ef567890ab12cd34ef567890",
  "amount_kobo": 5000,
  "currency": "NGN",
  "status": "SUCCESS",
  "verified_at": "2026-11-28T11:30:00+01:00",
  "message": "Payment confirmed."
}
```

Paystack `data.status` mapping:

- `success` → tinyPay `SUCCESS` only if reference, amount (kobo), and currency match
- `failed` → `FAILED` (from `PENDING` only)
- `abandoned` → `CANCELLED` (from `PENDING` only)
- `pending` / `ongoing` / `processing` / `queued` → remain `PENDING`
- `reversed` → remain `PENDING` (not treated as paid; already-`SUCCESS` rows are never downgraded)

Integrity mismatches leave the tinyPay status unchanged. A later `SUCCESS` row is never moved back to `PENDING`, `FAILED`, or `CANCELLED`.

After Paystack checkout, customers return to `/payment/return?reference=...` (Paystack also sends `trxref`). The page asks Django to verify; the query string is not proof of payment.

### Paystack webhooks

`POST /api/payments/webhooks/paystack/`

Paystack Dashboard (test mode) → Settings → API Keys & Webhooks → Webhook URL:

`http://<public-host>/api/payments/webhooks/paystack/`

On localhost, expose Django with a tunnel (for example ngrok) and add that host to `DJANGO_ALLOWED_HOSTS`.

Signature: HMAC-SHA512 of the **raw body** using `PAYSTACK_SECRET_KEY`, sent as `x-paystack-signature`. Compared with `hmac.compare_digest`. Unsigned or invalid signatures are rejected (`400`).

Supported events:

- `charge.success` — may set tinyPay `SUCCESS` only after the same amount, currency, reference, and payment-status checks used by verification.

Other events are acknowledged (`200`) and ignored. Unknown references do not create transactions.

Deduplication: `WebhookEvent` is unique on `(provider, event_type, event_id)`. Duplicates return `200` without applying the payment again.

Response behaviour:

- `200` — processed, duplicate, unsupported, unknown reference, or integrity mismatch (no SUCCESS)
- `400` — invalid signature or malformed JSON (Paystack may retry; the payload will not become valid)
- `503` — secret key missing
- `500` — unexpected database/processing failure (Paystack should retry)

Environment (backend `.env`, test keys only):

```text
PAYSTACK_SECRET_KEY=
PAYSTACK_PUBLIC_KEY=
PAYSTACK_BASE_URL=https://api.paystack.co
TINYPAY_FRONTEND_ORIGIN=http://127.0.0.1:5173
PAYSTACK_CALLBACK_URL=http://127.0.0.1:5173/payment/return
```

The checkout Continue button uses the create endpoint. Amounts still come from `GET /api/health/`. The prepared screen shows the Django `reference` and `status`; it never marks a payment successful.

### Checkout history (frontend)

There is no API that lists all transactions. The browser stores only references in `localStorage` (`tinypay.transactionReferences`).

- `/transactions` — history for this device, plus look up a known `TNY_` reference
- `/transactions/:reference` — details from `GET /api/payments/transactions/{reference}/`

Status is always loaded from Django. PENDING checkouts can call `POST .../verify/`. Customer emails are not shown on history or detail pages.

## Backend tests

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python manage.py test
```

## Security notes

- Never commit `.env` files.
- Never expose the Paystack secret key in the frontend.
- Never trust client-supplied status, references, or arbitrary amounts.
- Do not store card numbers, CVV, PINs, or bank credentials.
- The backend will independently verify payment status before marking a transaction as paid.
- LocMemCache does not share rate-limit state across Gunicorn workers. Set `REDIS_URL` in production.

## Deployment

Production layout:

- Frontend: Vercel (Vite static build)
- Backend: Render (Gunicorn + Django)
- Database: Render managed PostgreSQL (`DATABASE_URL`)
- Payments: Paystack **test mode** only

This repository does not create hosting accounts or inject credentials. Configure the dashboards below.

### Backend environment (Render)

Required:

- `DJANGO_SECRET_KEY`
- `DJANGO_DEBUG=False`
- `DJANGO_ALLOWED_HOSTS` (your Render hostname, for example `tinypay-api.onrender.com`)
- `DATABASE_URL` (from the Render PostgreSQL addon)
- `CORS_ALLOWED_ORIGINS` (`https://<your-vercel-app>.vercel.app`)
- `CSRF_TRUSTED_ORIGINS` (`https://<your-vercel-app>.vercel.app`)
- `TINYPAY_FRONTEND_ORIGIN` (`https://<your-vercel-app>.vercel.app`)
- `PAYSTACK_CALLBACK_URL` (`https://<your-vercel-app>.vercel.app/payment/return`)
- `PAYSTACK_SECRET_KEY` (test secret only)
- `TINYPAY_AMOUNTS_KOBO`

Recommended:

- `TINYPAY_TRUST_PROXY=True`
- `TINYPAY_NUM_PROXIES=1`
- `DJANGO_SECURE_SSL_REDIRECT=True`
- `POSTGRES_SSLMODE=require`
- `REDIS_URL` (Render Redis, for shared rate limits)
- `TINYPAY_ENABLE_API_DOCS=False`
- `TINYPAY_THROTTLE_ENABLED=True`

Optional: `PAYSTACK_PUBLIC_KEY`, `PAYSTACK_BASE_URL`, `RENDER_EXTERNAL_HOSTNAME` (set automatically on Render).

`render.yaml` at the repo root describes the web service. Create a PostgreSQL database on Render and attach it so `DATABASE_URL` is injected. Create Redis if you want shared throttling.

Start command (also in `render.yaml`):

```text
python manage.py migrate --noinput && gunicorn config.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --timeout 45
```

Health check: `GET /api/health/`.

### Frontend environment (Vercel)

Root directory: `frontend`.

Build command: `npm run build`. Output directory: `dist`.

Environment (Production):

```text
VITE_API_BASE_URL=https://<your-render-service>.onrender.com/api
```

Do not put Paystack secrets in Vercel. `frontend/vercel.json` rewrites unknown paths to `index.html` so `/transactions`, `/transactions/:reference`, and `/payment/return` work on refresh.

### Paystack test mode (after both URLs exist)

1. Keep live keys unused.
2. Callback URL: `https://<vercel-app>/payment/return`
3. Webhook URL: `https://<render-service>/api/payments/webhooks/paystack/`
4. Webhooks are server-to-server. CORS and browser CSRF do not apply. HMAC-SHA512 of the raw body remains required.

### Render dashboard steps

1. New Web Service from this Git repository.
2. Root directory `backend`, Python, build and start commands from `render.yaml`.
3. New PostgreSQL instance; copy `DATABASE_URL` onto the web service.
4. Set the environment variables listed above.
5. Deploy, then open `https://<service>/api/health/`.

### Vercel dashboard steps

1. New Project from the same Git repository.
2. Framework preset Vite, root `frontend`.
3. Set `VITE_API_BASE_URL` to the Render API including `/api`.
4. Deploy.
5. Put the Vercel origin into Render `CORS_ALLOWED_ORIGINS` and `CSRF_TRUSTED_ORIGINS`, then redeploy the API if those values were missing on the first backend deploy.
