# Twiggy Genie

An AI-powered conversational food ordering platform built using FastAPI,
React, Groq AI and the Model Context Protocol (MCP).

## Live Deployment

- Application: https://twiggygenie-spandanas28.vercel.app
- API documentation: https://twiggygenie-spandanas28.vercel.app/docs
- Health check: https://twiggygenie-spandanas28.vercel.app/health
- Remote MCP: https://twiggygenie-spandanas28.vercel.app/mcp

Hosted on Vercel Hobby with Neon PostgreSQL.

Select **Try demo** to access the application without registration.

### Production Verification

Verified on December 27, 2026:

- All 8 mandatory MCP tools discovered remotely.
- All 16 MCP workflow tests passed remotely.
- Dietary, allergen and budget enforcement tests passed.
- Order preview, confirmation, tracking and cancellation passed.
- User isolation and confirmation replay protection passed.
- Frontend and backend health checks passed.
- All 120 restaurants and 3,000 dishes loaded.

The AI intent evaluation is reported separately from deterministic MCP tests.

## Overview

Twiggy Genie helps users discover restaurants, find suitable dishes,
manage shopping carts and place simulated food orders through natural
language conversations.

The application incorporates dietary preferences, allergen exclusions,
spending budgets, delivery estimates and explicit order confirmation.

## Features

- User registration, authentication and demo access
- Personalized AI food recommendations
- Restaurant and menu discovery
- Authenticated remote MCP server
- Eight commerce MCP tools
- Shopping cart management
- Budget tracking
- Dietary and allergen guardrails
- Closed restaurant validation
- Order previews and explicit user confirmation
- Additional confirmation for high-value orders
- Order tracking and cancellation
- Streaming chat responses and visible tool activity
- User-specific conversation, cart and order data

All restaurants and orders are simulated. No real payment or food
delivery is initiated.

## Technology Stack

| Component        | Technology              |
| ---------------- | ----------------------- |
| Frontend         | React, TypeScript, Vite |
| Backend          | Python, FastAPI         |
| AI provider      | Groq                    |
| Language model   | GPT-OSS 20B / 120B      |
| Tool integration | Model Context Protocol  |
| Database         | SQLite / PostgreSQL     |
| ORM              | SQLAlchemy              |
| Authentication   | JWT, Argon2             |
| Deployment       | Vercel, Neon, Docker    |
| Testing          | Python, HTTPX, Pytest   |

## Dataset

The application uses the provided Twiggy Genie V1 dataset:

- 120 restaurants
- 3,000 dishes
- 40 evaluation intents
- 6 cities

Dataset location: `data/twiggy_genie_v1/`

## Local Setup

### 1. Create a virtual environment

```powershell
python -m venv .venv
```

### 2. Install backend dependencies

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 3. Environment configuration

Copy `.env.example` to `.env`.

Configure the following variables:

```env
DATABASE_URL=sqlite:///./twiggy.db
JWT_SECRET=replace_with_a_secure_random_secret
ACCESS_TOKEN_EXPIRE_MINUTES=1440
GROQ_API_KEY=your_groq_api_key
GROQ_MODEL=openai/gpt-oss-20b
MCP_INTERNAL_URL=http://127.0.0.1:8000/mcp
```

Generate a secure JWT secret using:

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_hex(32))"
```

Never commit actual API keys or secrets.

### 4. Build the frontend

```powershell
cd frontend
npm ci
npm run build
cd ..
```

### 5. Start the application

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload
```

## Application Endpoints

| Service               | Local URL                    |
| --------------------- | ---------------------------- |
| Web application       | http://127.0.0.1:8000        |
| Swagger documentation | http://127.0.0.1:8000/docs   |
| Health check          | http://127.0.0.1:8000/health |
| MCP server            | http://127.0.0.1:8000/mcp    |

## Demo Access

1. Open the web application.
2. Select Try demo.
3. Choose a city and dietary preference.
4. Enter any allergens to exclude.
5. Set a budget.
6. Click Start exploring.

No existing account is required for demo access.

Example prompt:

> Order something spicy under 300 that arrives in 30 minutes,
> no peanuts, I am vegetarian.

Review the generated order preview and explicitly confirm
before the simulated order is placed.

## MCP Tools

The authenticated MCP server exposes eight tools:

| Tool               | Purpose                              |
| ------------------ | ------------------------------------ |
| search_restaurants | Find matching restaurants and dishes |
| get_menu           | Retrieve a restaurant menu           |
| add_to_cart        | Manage cart items                    |
| view_cart          | Retrieve the current cart            |
| preview_order      | Generate an order preview            |
| place_order        | Place a confirmed simulated order    |
| track_order        | Retrieve order status                |
| cancel_order       | Cancel an eligible order             |

The MCP server uses Streamable HTTP and bearer-token authentication.

## Security and Guardrails

- Password hashing using Argon2
- JWT authentication
- User-specific cart and order isolation
- Server-side dietary and allergen validation
- Budget enforcement
- Restaurant availability validation
- Explicit order confirmation
- Expiring order previews
- Protection against confirmation replay
- DNS rebinding protection for MCP
- Environment-based secret configuration

Restaurant descriptions are treated as untrusted data.

Dietary and allergen information is based on the simulated catalogue
and is not independently verified for real-world food safety.

## Testing

Run the following commands while the backend is running:

### MCP smoke test

```powershell
.\.venv\Scripts\python.exe tests\mcp_smoke.py
```

### MCP workflow test

```powershell
.\.venv\Scripts\python.exe tests\mcp_flow.py
```

### AI agent evaluation

```powershell
.\.venv\Scripts\python.exe tests\evaluate.py --limit 25 --delay 15 --output tests/eval_results.json
```

## Evaluation Results

The eight mandatory MCP tools were successfully discovered.

All 16 MCP workflow tests passed.

The React production build completed successfully.

### AI evaluation

| Metric                         | Baseline | Latest attempt |
| ------------------------------ | -------: | -------------: |
| Official intents evaluated     |       25 |             25 |
| Automated passes               |       10 |              6 |
| Assertion failures             |        0 |              0 |
| Manual review required         |        8 |              4 |
| Execution errors               |        7 |             15 |
| Automated success rate         |      40% |            24% |
| Recorded constraint violations |        0 |              0 |

The latest three-intent smoke test recorded two automated passes,
one manual-review case and no execution errors.

The full evaluation was affected by Groq API rate limits. Backend
logs confirmed HTTP 429 errors after exhausting the available request
quota. These errors are reported separately and are not classified
as successful evaluations.

Manual-review cases require semantic verification.

Detailed results:

- `tests/eval_results_baseline.json`
- `tests/eval_results_latest_attempt.json`
- `tests/eval_smoke.json`
- `tests/eval_results.json`

Zero recorded constraint violations does not imply that all possible
violations have been ruled out.


## Production AI Evaluation

| Metric | GPT-OSS 20B | GPT-OSS 120B |
|---|---:|---:|
| Official intents evaluated | 25 | 3 |
| Passed | 6 | 2 |
| Failed | 0 | 0 |
| Manual review required | 3 | 1 |
| Execution errors | 16 | 0 |
| Automated success rate | 24% | 66.67% |
| Recorded constraint violations | 0 | 0 |
| Average tool calls | 1.0 | 6.0 |
| Average latency (ms) | 15289.52 | 33582.0 |
| Estimated cost (USD) | 0.001664 | 0.001845 |

Detailed evaluation evidence:

- [Public 25-intent evaluation](tests/eval_public.json)
- [GPT-OSS 120B smoke evaluation](tests/eval_120b_smoke.json)

Vercel runtime logs confirmed upstream Groq HTTP 429 rate limiting.
Production was switched to openai/gpt-oss-120b, and a subsequent
three-intent smoke test completed without execution errors.

The smoke test is not a replacement for the full evaluation.
Zero recorded violations does not establish complete safety.
Free-tier AI availability remains subject to provider quotas.

## Deployment

The supplied Dockerfile builds the React frontend and serves it
through the FastAPI application.

Deployment requires environment variables for the database,
JWT secret, Groq credentials and MCP host/origin allowlists.

## Known Limitations

- AI availability depends on Groq API quotas.
- Model-generated responses may require semantic review.
- Restaurant and delivery data are simulated.
- No real payment processing is implemented.
- SQLite storage requires a persistent filesystem for durable
  production data.

## Architecture

See `ARCHITECTURE.md` for component design and system workflows.

## AI Usage Disclosure

ChatGPT was used to assist with architecture planning, implementation,
code generation, debugging, frontend development, evaluation scripts
and documentation.

The implementation was assembled in VS Code and tested locally using
PowerShell, Swagger UI and the web application.

Evaluation results are retained to distinguish verified functionality,
manual-review cases and unresolved execution errors.

## External MCP Client Setup

Remote server: https://twiggygenie-spandanas28.vercel.app/mcp

Transport: Streamable HTTP

Create a fresh test user and obtain a bearer token using PowerShell:

```powershell
$test = Invoke-RestMethod -Method Post -Uri "https://twiggygenie-spandanas28.vercel.app/api/eval/token" -ContentType "application/json" -Body '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}'
$token = $test.token
Set-Clipboard -Value $token
```

Connect your MCP client to the remote server using the HTTP header
Authorization: Bearer followed by the generated token.

Each token belongs to a fresh, isolated evaluation user.
No shared account credentials are required.

The public server was verified using the official Python MCP SDK.
All eight tools were discovered and all sixteen workflow tests passed.

For browser testing, select Try demo on the live application.
Registration and login are also available.

### Feature Status

- M1-M3: Authentication, commerce API and remote MCP implemented and tested.
- M4-M5: AI ordering, confirmation and server-side guardrails implemented.
- M6: 25-intent evaluation and separate model smoke test documented.
- G1: Streaming responses and visible tool traces implemented.
- Real payments and deliveries are not performed.
- AI availability remains subject to Groq provider quotas.
