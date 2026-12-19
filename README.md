# Academy Management API

A role-based REST API for running a small academy: batches, students, monthly fees, daily attendance and an owner dashboard. Built with **FastAPI** and **async SQLAlchemy** on **PostgreSQL**, with JWT authentication, Alembic migrations and an async Pytest suite.

## Table of Contents

- [Features](#features)
- [Tech Stack](#tech-stack)
- [Architecture](#architecture)
- [Roles and Permissions](#roles-and-permissions)
- [API Endpoints](#api-endpoints)
- [Run Locally](#run-locally)
- [Environment Variables](#environment-variables)
- [Run the Tests](#run-the-tests)
- [Example Workflow](#example-workflow)
- [Design Decisions](#design-decisions)
- [Project Structure](#project-structure)
- [Known Limitations and Roadmap](#known-limitations-and-roadmap)
- [Author](#author)

## Features

- **JWT authentication**: short-lived access tokens, refresh tokens and Argon2 password hashing
- **Role-based access control**: `OWNER` has full access; `TEACHER` can mark attendance and view students
- **Batches and students**: full CRUD with pagination, search (name or phone) and filters
- **Fee engine**
  - Bulk monthly fee generation per batch, idempotent and race-safe (`INSERT ... ON CONFLICT DO NOTHING`)
  - Payments with automatic `UNPAID / PARTIAL / PAID` status, overpayment protection and row-level locking
  - Defaulters report for the current month (or any month)
- **Attendance**: bulk marking per batch and day as an upsert (`ON CONFLICT DO UPDATE`)
- **Dashboard**: one SQL statement returns active students, collected and pending fees, and absentees today
- **Integrity enforced by the database**: unique, foreign-key and check constraints, not only application code
- **Alembic migrations** and a **Pytest** suite that runs against a separate test database

## Tech Stack

| Layer | Technology |
|---|---|
| Language / framework | Python 3.12+, FastAPI |
| ORM / driver | SQLAlchemy 2.x (async), asyncpg |
| Database / migrations | PostgreSQL, Alembic |
| Validation / settings | Pydantic v2, pydantic-settings |
| Security | PyJWT, Argon2 (argon2-cffi) |
| Testing | Pytest, pytest-asyncio, HTTPX AsyncClient |

## Architecture

```
                    HTTP request
                         |
                         v
   +----------------------------------------------+
   |  app/main.py   CORS, error handler, routers  |
   +----------------------------------------------+
                         |
                         v
   +----------------------------------------------+
   |  app/api/v1/*   Routers (HTTP only)          |
   |  auth | batches | students | fees |          |
   |  attendance | dashboard                      |
   |  app/api/deps.py  current user, role checks  |
   +----------------------------------------------+
                         |  validated Pydantic schemas
                         v
   +----------------------------------------------+
   |  app/services/*   Business logic             |
   |  fee generation, payments, upserts, queries  |
   +----------------------------------------------+
                         |  async SQLAlchemy session
                         v
   +----------------------------------------------+
   |  app/models/*   ORM models                   |
   |  User  Batch  Student  Fee  Attendance       |
   +----------------------------------------------+
                         |
                         v
                 PostgreSQL (asyncpg)
        constraints, indexes, Alembic migrations

   app/core/    config, security (JWT, Argon2), time, exceptions
   app/db/      engine, session dependency, declarative Base
   app/schemas/ request and response models (Pydantic)
```

Routers stay thin, services own the business rules, and the database enforces the invariants: one fee per student per month, one attendance record per student per day, and `paid_amount <= total_amount`.

## Roles and Permissions

| Area | OWNER | TEACHER |
|---|---|---|
| View students | yes | yes |
| Create, update, delete students | yes | no |
| Batches (all operations) | yes | no |
| Fees (generate, pay, list, defaulters) | yes | no |
| Mark and view attendance | yes | yes |
| Dashboard summary | yes | no |
| Register new users | yes | no |

The first account ever registered becomes the `OWNER`. After that, only an OWNER can create `TEACHER` accounts. Requests without a valid token get `401`; requests with a valid token but the wrong role get `403`.

## API Endpoints

Base path: `/api/v1`. Interactive docs: `http://127.0.0.1:8000/docs`.

| Method | Endpoint | Access | Description |
|---|---|---|---|
| POST | `/auth/register` | First user, then OWNER | First account becomes OWNER; afterwards only an OWNER can add TEACHERs |
| POST | `/auth/login` | Public | Returns access and refresh tokens |
| POST | `/auth/refresh` | Refresh token | Returns a new access token |
| POST | `/batches` | OWNER | Create a batch |
| GET | `/batches` | OWNER | List batches (`skip`, `limit`, `search`) |
| GET / PATCH / DELETE | `/batches/{id}` | OWNER | Read, update or delete (delete is blocked while students exist) |
| GET | `/students` | OWNER, TEACHER | List students (`skip`, `limit`, `search`, `batch_id`, `is_active`) |
| GET | `/students/{id}` | OWNER, TEACHER | Read one student |
| POST | `/students` | OWNER | Create a student |
| PATCH / DELETE | `/students/{id}` | OWNER | Update or delete (delete is blocked once fees or attendance exist) |
| POST | `/fees/generate` | OWNER | Bill all active students of a batch for a month; returns `created` and `skipped` |
| POST | `/fees/{id}/pay` | OWNER | Record a payment; updates status and rejects overpayment |
| GET | `/fees` | OWNER | List fees (`status`, `batch_id`, `month`, `student_id`, pagination) |
| GET | `/fees/defaulters` | OWNER | Unpaid students for a month (`month`, `include_partial`) |
| POST | `/attendance/mark` | OWNER, TEACHER | Bulk mark a batch for a date (upsert) |
| GET | `/attendance` | OWNER, TEACHER | Attendance for `batch_id` and `date` |
| GET | `/dashboard/summary` | OWNER | Students, collected, pending, absent today |

List endpoints return `{"items": [...], "total": 42, "skip": 0, "limit": 20}`.

## Run Locally

**Prerequisites:** Python 3.12+ and PostgreSQL 14+ running on `localhost:5432`.

```bash
# 1. Clone and create a virtual environment
git clone https://github.com/Shahan-Waheed728/acedemy-management-api.git
cd acedemy-management-api
python -m venv .venv
.venv\Scripts\activate          # Windows PowerShell
# source .venv/bin/activate     # macOS / Linux

# 2. Install dependencies
pip install -r requirements.txt

# 3. Create the database (psql or pgAdmin)
#    CREATE DATABASE academy;

# 4. Configure the environment
copy .env.example .env          # macOS / Linux: cp .env.example .env
#    then edit DATABASE_URL and SECRET_KEY
python -c "import secrets; print(secrets.token_hex(32))"   # use the output as SECRET_KEY

# 5. Apply migrations and start the server
alembic upgrade head
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/docs`. **Register first**: the first account created becomes the OWNER. Log in, click **Authorize** and paste the `access_token`. Access tokens expire after 15 minutes; log in again or use `/auth/refresh` to get a new one.

## Environment Variables

| Variable | Example | Notes |
|---|---|---|
| `DATABASE_URL` | `postgresql+asyncpg://postgres:password@localhost:5432/academy` | Must use the `asyncpg` driver |
| `SECRET_KEY` | 64 random hex characters | At least 32 characters; never commit it |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `15` | Optional |
| `REFRESH_TOKEN_EXPIRE_DAYS` | `7` | Optional |
| `CORS_ORIGINS` | `["http://localhost:3000"]` | Optional, JSON list |
| `TIMEZONE` | `Asia/Karachi` | IANA name; decides what "today" and "this month" mean |

`.env` is ignored by Git. Use `.env.example` as the template.

## Run the Tests

Tests use a **separate database** and refuse to run against any database whose name does not end in `_test`.

```bash
# once, in psql or pgAdmin:  CREATE DATABASE academy_test;
pytest -v
```

The test database name is derived from your `.env` (`academy` becomes `academy_test`). Set `TEST_DATABASE_URL` to override it. Tables are created automatically and cleared between tests.

| Area | What the 10 tests check |
|---|---|
| Authentication | First user becomes OWNER; anonymous registration is blocked; duplicate emails are rejected; login errors do not reveal which emails exist; refresh and access tokens are not interchangeable |
| Permissions | A teacher can view students but gets `403` on batches, fees, dashboard and student writes |
| Fee generation | Inactive students are skipped; running it twice creates no duplicates; amounts come from the batch |
| Payments | Partial then full payment updates status and balance; overpayment and invalid amounts are rejected without changing the fee |
| Defaulters | Paid fees never appear; partial fees appear only with `include_partial` |
| Concurrency | Five simultaneous payments never push `paid_amount` above the fee total |

## Example Workflow

All requests below can be sent from the Swagger page. Authorize with the OWNER token first.

**1. Create a batch** (`POST /batches`)

```json
{"name": "Class 9-A", "timing": "4:00 PM - 6:00 PM", "monthly_fee": 5000}
```

**2. Add a student** (`POST /students`)

```json
{"full_name": "Ahmed Khan", "phone": "03001234567", "guardian_phone": "03007654321", "batch_id": 1}
```

**3. Generate fees for a month** (`POST /fees/generate`)

```json
{"batch_id": 1, "month": "2026-12"}
```

Response: `{"batch_id": 1, "month": "2026-12", "created": 1, "skipped": 0}`. Running it again returns `created: 0, skipped: 1`.

**4. Record a payment** (`POST /fees/1/pay`)

```json
{"amount_paid": 2000}
```

The fee becomes `PARTIAL` with a balance of `3000.00`. Paying more than the remaining balance returns `400`.

**5. Mark attendance** (`POST /attendance/mark`, allowed for teachers too)

```json
{
  "batch_id": 1,
  "date": "2026-12-19",
  "records": [
    {"student_id": 1, "status": "PRESENT"}
  ]
}
```

Sending the same request again updates the existing records instead of creating duplicates.

**6. Check the dashboard** (`GET /dashboard/summary`)

```json
{
  "total_students": 1,
  "total_collected_this_month": "2000.00",
  "total_pending_this_month": "3000.00",
  "total_absent_today": 0
}
```

## Design Decisions

- **The database enforces the rules.** `UNIQUE (student_id, month)` on fees and `UNIQUE (student_id, date)` on attendance, plus check constraints such as `paid_amount <= total_amount`, protect the data even if application code has a bug.
- **Fee generation is one atomic statement.** `INSERT ... ON CONFLICT DO NOTHING ... RETURNING` creates fees for a whole batch in a single round trip. Simultaneous requests cannot create duplicates, and the `created` and `skipped` counts are exact.
- **Payments take a row lock.** `SELECT ... FOR UPDATE` makes concurrent payments queue up instead of overwriting each other, so a fee can never be overpaid.
- **Attendance is an upsert** with sorted rows, so simultaneous requests lock rows in the same order and cannot deadlock.
- **The dashboard is a single SQL query** built from aggregates (`SUM`, `COUNT`), not Python loops.
- **Money is stored as `NUMERIC(10, 2)`** and returned as strings (for example `"5000.00"`) to avoid floating-point rounding errors.
- **Deletes are protected.** Foreign keys use `ON DELETE RESTRICT`, so a batch with students, or a student with fees or attendance, cannot be removed by accident. Set `is_active` to `false` instead.
- **"Today" uses the academy's timezone** (`TIMEZONE`, default `Asia/Karachi`), not the server clock, so dates are correct on a UTC server.
- **Registration is closed after the first user.** The first account becomes OWNER under a PostgreSQL advisory lock, so two simultaneous requests cannot both become OWNER.

## Project Structure

```
app/
  main.py          app factory, CORS, error handler
  api/             deps.py and v1/ routers
  core/            config, security, time, exceptions
  db/              base.py, session.py
  models/          SQLAlchemy models
  schemas/         Pydantic schemas
  services/        business logic
alembic/           migrations
tests/             pytest suite
```

## Known Limitations and Roadmap

- Refresh tokens are stateless, so they cannot be revoked until they expire (7 days by default)
- Only the running `paid_amount` is stored; there is no per-payment history yet
- No frontend; the API is documented through the built-in Swagger UI

Planned improvements:

- [ ] Payment history table (date, amount and who recorded it)
- [ ] Refresh-token storage and revocation (logout)
- [ ] Attendance reports per student and per month
- [ ] Dockerfile and `docker-compose.yml` for one-command setup
- [ ] GitHub Actions workflow that runs the test suite

## Author

**Shahan Waheed**: Python Developer, Attock, Pakistan

- GitHub: [@Shahan-Waheed728](https://github.com/Shahan-Waheed728)
- LinkedIn: https://www.linkedin.com/in/shahan-waheed-ba1667363/
