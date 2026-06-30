# Build Plan — HAMS MediBook
## Hospital Appointment System (WhatsApp + Admin Panel)

> **Scope:** 1 hospital, 1 department, multiple doctors
> **Stack:** FastAPI · Supabase · WhatsApp Cloud API · Retool · Railway
> **Full specs:** See `HAMS_Implementation_PRD.md`

---

## How to read this plan

Each phase has numbered steps. Each step has:
- **What you build**
- **Tasks** — the exact things to do
- **Done when** — how you know it works before moving on

Do not skip ahead. Each step depends on the previous one.

---

## Phase 0 — Accounts & Local Setup
*Goal: all services created, local environment working*

### Step 0.1 — Create accounts (one-time)

- [ ] Create a [Supabase](https://supabase.com) account → create a new project → note down:
  - Project URL (`https://xxx.supabase.co`)
  - Anon key
  - Database connection string (Settings → Database → Connection string → URI)
- [ ] Create a [Railway](https://railway.app) account (connect with GitHub)
- [ ] Create a [Retool](https://retool.com) account (free tier)
- [ ] Create a [Meta Developer](https://developers.facebook.com) account → create an App → set up WhatsApp Business (Cloud API)
  - Note down: Phone Number ID, WhatsApp Business Account ID, temporary access token
  - ⚠️ Meta template approval takes 1–3 days — submit confirmation + reminder templates early

### Step 0.2 — Local Python environment

- [ ] Make sure Python 3.10+ is installed (`python3 --version`)
- [ ] Activate the existing venv: `source venv/bin/activate`
- [ ] Install core packages:
  ```
  pip install fastapi uvicorn sqlalchemy asyncpg alembic python-dotenv
  pip install python-jose[cryptography] passlib[argon2] httpx pydantic
  ```
- [ ] Create `requirements.txt`: `pip freeze > requirements.txt`

### Step 0.3 — Create project folder structure

```
Hospital/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   └── database.py
│   │   └── modules/
│   │       ├── identity/
│   │       ├── catalog/
│   │       ├── scheduling/
│   │       ├── booking/
│   │       ├── notifications/
│   │       └── conversation/
│   ├── migrations/
│   └── requirements.txt
├── .env
└── .env.example
```

- [ ] Create `.env` file (never commit this to GitHub):
  ```
  DATABASE_URL=postgresql+asyncpg://postgres:[password]@[host]/postgres
  JWT_SECRET=your-random-long-secret-here
  WHATSAPP_TOKEN=your-meta-token
  WHATSAPP_PHONE_NUMBER_ID=your-phone-number-id
  WHATSAPP_VERIFY_TOKEN=any-string-you-choose
  ```

**Done when:** `source venv/bin/activate` works, all accounts exist, `.env` has real values.

---

## Phase 1 — Database
*Goal: all tables created in Supabase*

### Step 1.1 — Set up Alembic (database migration tool)

- [ ] Inside `backend/`, run: `alembic init migrations`
- [ ] Edit `migrations/env.py` to point to your `DATABASE_URL` from `.env`
- [ ] Edit `alembic.ini` to remove hardcoded DB URL (read from env instead)

### Step 1.2 — Create the database models

Create SQLAlchemy models (Python classes that map to DB tables):

- [ ] `hospitals` — name, timezone, working hours
- [ ] `departments` — name, hospital_id
- [ ] `doctors` — name, department_id, qualification, fee, slot_duration_minutes, active
- [ ] `users` — phone, email, type (patient/staff)
- [ ] `patient_profiles` — full_name, dob, gender, preferred_language, linked to user
- [ ] `staff_users` — linked to users, has role
- [ ] `roles` — name, permissions (JSON)
- [ ] `appointments` — doctor_id, patient_profile_id, slot_start_at, slot_end_at, status, source
- [ ] `appointment_events` — audit log, append-only
- [ ] `doctor_schedules` — weekday, start_time, end_time, per doctor
- [ ] `doctor_schedule_overrides` — specific date blocks
- [ ] `chat_sessions` — WhatsApp FSM state per user
- [ ] `hospital_holidays` — declared holidays
- [ ] `notifications` — delivery tracking (WhatsApp/SMS/email)

**Critical:** Add the double-booking prevention index on `appointments`:
```sql
CREATE UNIQUE INDEX uq_active_slot
  ON appointments (doctor_id, slot_start_at)
  WHERE status IN ('booked', 'checked_in', 'completed');
```

### Step 1.3 — Run migrations

- [ ] `alembic revision --autogenerate -m "initial schema"`
- [ ] `alembic upgrade head`
- [ ] Open Supabase Studio → verify all tables exist

**Done when:** All tables visible in Supabase Studio dashboard.

---

## Phase 2 — FastAPI Skeleton
*Goal: the API runs locally and connects to Supabase*

### Step 2.1 — Basic app

- [ ] Create `backend/app/main.py` with:
  - FastAPI app instance
  - A health check route: `GET /health` → returns `{"status": "ok"}`
  - CORS middleware (allow all origins for now)
- [ ] Create `backend/app/core/config.py` — reads all env vars
- [ ] Create `backend/app/core/database.py` — async SQLAlchemy engine + session

### Step 2.2 — Run locally

- [ ] Start the server: `uvicorn app.main:app --reload`
- [ ] Open browser: `http://localhost:8000/docs` → see the interactive API docs (Swagger UI)
- [ ] Hit `GET /health` → see `{"status": "ok"}`

**Done when:** `localhost:8000/docs` loads and `/health` returns ok.

---

## Phase 3 — Doctor & Slot Listing API
*Goal: staff and the bot can fetch available slots*

### Step 3.1 — Doctor endpoints

- [ ] `GET /api/v1/doctors` — list all active doctors (optionally filter by department)
- [ ] `POST /api/v1/doctors` — create a doctor (admin only, skip auth for now)
- [ ] `PATCH /api/v1/doctors/{id}` — edit doctor

### Step 3.2 — Schedule endpoints

- [ ] `PUT /api/v1/doctors/{id}/schedule` — set weekly recurring hours
- [ ] `POST /api/v1/doctors/{id}/schedule/overrides` — block a specific date

### Step 3.3 — Slot generation

- [ ] `GET /api/v1/doctors/{id}/slots?date=YYYY-MM-DD`
  - Compute available slots from: schedule − overrides − existing booked appointments
  - Return list of available `{slot_start_at, slot_end_at}` objects
  - Add test data: 1 doctor, Mon–Fri 10am–1pm, 15-min slots

**Done when:** Hitting `/api/v1/doctors/1/slots?date=2026-06-16` in the browser returns a JSON list of available time slots.

---

## Phase 4 — Booking API
*Goal: appointments can be created with no double-bookings*

### Step 4.1 — Create appointment

- [ ] `POST /api/v1/appointments`
  - Accept: doctor_id, patient_profile_id, slot_start_at, source
  - Use `SELECT FOR UPDATE` to lock the slot row during the transaction
  - Insert appointment with status `booked`
  - Write an `appointment_events` row (audit)
  - Return the created appointment

### Step 4.2 — State transitions

- [ ] `POST /api/v1/appointments/{id}/cancel` — status → `cancelled`
- [ ] `POST /api/v1/appointments/{id}/reschedule` — cancel old, create new
- [ ] `POST /api/v1/appointments/{id}/check-in` — status → `checked_in`
- [ ] `POST /api/v1/appointments/{id}/complete` — status → `completed`
- [ ] `GET /api/v1/appointments/{id}/history` — return all `appointment_events` rows

### Step 4.3 — Test double-booking prevention

- [ ] Try booking the same slot twice simultaneously via the Swagger UI
- [ ] Second request must return an error ("slot already taken")
- [ ] Only 1 appointment row should exist in Supabase

**Done when:** Double-booking attempt fails cleanly; appointment history shows correct audit trail.

---

## Phase 5 — Auth (Staff Login)
*Goal: admin panel can log in; API routes are protected*

### Step 5.1 — Auth endpoints

- [ ] `POST /api/v1/auth/login` — email + password → returns access token (15 min) + refresh token (7 days)
- [ ] `POST /api/v1/auth/refresh` — swap refresh token for new access token

### Step 5.2 — Password hashing

- [ ] Use `passlib` with Argon2 for hashing passwords
- [ ] Seed 1 admin user in the DB manually via Supabase Studio (for testing)

### Step 5.3 — Protect routes

- [ ] Add a `get_current_user` dependency to FastAPI
- [ ] Apply it to all `/api/v1/` routes except `/auth/login` and `/auth/refresh`
- [ ] Test: hitting a protected route without a token → `401 Unauthorized`

**Done when:** Login returns a JWT, protected routes return 401 without it.

---

## Phase 6 — Deploy FastAPI to Railway
*Goal: your API is live on the internet*

### Step 6.1 — Prepare for deployment

- [ ] Create a GitHub repo and push your `backend/` folder
- [ ] Create a `Procfile` in backend root:
  ```
  web: uvicorn app.main:app --host 0.0.0.0 --port $PORT
  ```
- [ ] Make sure `requirements.txt` is up to date

### Step 6.2 — Deploy on Railway

- [ ] Go to Railway → New Project → Deploy from GitHub repo
- [ ] Set all environment variables in Railway dashboard (same as your `.env`)
- [ ] Railway gives you a public URL like `https://your-app.railway.app`

### Step 6.3 — Verify

- [ ] Open `https://your-app.railway.app/docs` → Swagger UI loads
- [ ] Hit `/health` → `{"status": "ok"}`
- [ ] Test login endpoint from the public URL

**Done when:** API is live at a public Railway URL.

---

## Phase 7 — Retool Admin Panel
*Goal: hospital staff can manage appointments in a browser*

### Step 7.1 — Connect Retool to your backend

- [ ] Log in to Retool → Create a new app called "MediBook Admin"
- [ ] Add a REST API resource pointing to your Railway URL
- [ ] Add a Postgres resource pointing directly to Supabase (for read-only dashboards)

### Step 7.2 — Build these 6 screens

**Screen 1 — Appointments Dashboard**
- [ ] Table component showing today's appointments (query Supabase directly)
- [ ] Columns: patient name, doctor, time, status, source
- [ ] Date picker to change the day
- [ ] Buttons per row: Check-in, Complete, Cancel (call FastAPI endpoints)

**Screen 2 — New Appointment**
- [ ] Search box for patient (by name or phone)
- [ ] Doctor dropdown
- [ ] Date picker → fetches available slots from `GET /api/v1/doctors/{id}/slots`
- [ ] Slot dropdown → "Book" button calls `POST /api/v1/appointments`

**Screen 3 — Doctor Management**
- [ ] Table of all doctors
- [ ] "Add doctor" form → calls `POST /api/v1/doctors`
- [ ] Edit/deactivate buttons per row

**Screen 4 — Schedule Management**
- [ ] Per-doctor weekly hours form → calls `PUT /api/v1/doctors/{id}/schedule`
- [ ] "Block date" form → calls `POST /api/v1/doctors/{id}/schedule/overrides`
- [ ] "Emergency leave" button → blocks today's remaining slots + triggers notifications

**Screen 5 — Patient Records**
- [ ] Search by name or phone
- [ ] Show profile + appointment history (query Supabase)
- [ ] Staff notes text field

**Screen 6 — Reports**
- [ ] Counters: bookings today, this week, no-shows, cancellations
- [ ] Channel mix: WhatsApp vs walk-in (pie or bar chart)

### Step 7.3 — Invite staff

- [ ] Invite front-desk and admin users via Retool's built-in user management

**Done when:** Staff can log into Retool and perform all 6 functions above.

---

## Phase 8 — WhatsApp Webhook (Receive Messages)
*Goal: your bot receives patient messages*

### Step 8.1 — Webhook verification

Meta requires your server to verify the webhook on setup:
- [ ] Create `POST /webhooks/whatsapp` and `GET /webhooks/whatsapp` endpoints
- [ ] `GET` handler: verify the `hub.verify_token` Meta sends matches your `WHATSAPP_VERIFY_TOKEN`
- [ ] Deploy to Railway (Meta needs a public HTTPS URL)
- [ ] In Meta Developer Console → WhatsApp → Configuration → paste your Railway webhook URL
- [ ] Webhook verified ✓

### Step 8.2 — Receive and log messages

- [ ] Parse the incoming webhook JSON payload
- [ ] Extract: sender phone number, message text, message type (text / interactive reply)
- [ ] Log to console for now: `print(f"Message from {phone}: {text}")`
- [ ] Always return `200 OK` to Meta immediately (Meta retries if it doesn't get 200)

**Done when:** Send "Hi" to your WhatsApp business number → see it printed in Railway logs.

---

## Phase 9 — WhatsApp Conversation FSM (Full Booking Flow)
*Goal: patients can book an appointment end-to-end via WhatsApp*

### Step 9.1 — Chat session management

- [ ] On every incoming message, look up or create a `chat_sessions` row for that phone number
- [ ] Session stores: current FSM state, in-progress data (chosen doctor, date, slot)
- [ ] Sessions expire after 10 minutes of inactivity

### Step 9.2 — FSM states

Implement each state as a handler function:

| State | Bot action | Next state on reply |
|---|---|---|
| `START` | Send main menu (list message) | → `MAIN_MENU` |
| `MAIN_MENU` | Waiting for menu tap | → `PROFILE_SELECT` or `MY_APPOINTMENTS` |
| `PROFILE_SELECT` | Show profile list | → `DOCTOR_SELECT` |
| `DOCTOR_SELECT` | Show doctor list | → `DATE_SELECT` |
| `DATE_SELECT` | Show available dates | → `SLOT_SELECT` |
| `SLOT_SELECT` | Show available times, DB-lock slot | → `CONFIRM` |
| `CONFIRM` | Show summary with Confirm/Cancel buttons | → `BOOKED` or `DOCTOR_SELECT` |
| `BOOKED` | Send confirmation message | → `START` |
| `MY_APPOINTMENTS` | List upcoming appointments | → `APPOINTMENT_ACTION` |
| `APPOINTMENT_ACTION` | Reschedule / Cancel / Back buttons | → reschedule or cancel flow |

- [ ] Implement each state handler
- [ ] Handle `help`, `agent`, `menu` keywords in any state
- [ ] Handle emergency keywords (emergency, chest pain, bleeding) → show ER number immediately

### Step 9.3 — Send interactive messages

Helper functions to send each message type:
- [ ] `send_list_message(phone, body, options)` — sends a WhatsApp list message via Meta API
- [ ] `send_reply_buttons(phone, body, buttons)` — sends reply buttons
- [ ] `send_text(phone, text)` — sends plain text

**Done when:** Send "Hi" on WhatsApp → tap through menus → appointment gets created in Supabase → confirmation received in WhatsApp.

---

## Phase 10 — Confirmations & Reminders
*Goal: patients receive WhatsApp messages automatically*

### Step 10.1 — Confirmation message on booking

- [ ] After a booking is committed, use FastAPI `BackgroundTasks` to send:
  - "✅ Booked! Reference: HMS-XXXX. Dr. [name] on [date] at [time]. ₹[fee]."
- [ ] This must be a **Meta-approved template message** (apply for approval in Step 0.1)

### Step 10.2 — Reminder scheduler

- [ ] Add a `reminders` table: appointment_id, due_at, type (24h / 2h), sent (bool)
- [ ] When an appointment is booked, insert 2 reminder rows (due_at = slot_start_at − 24h, and − 2h)
- [ ] Add a background job that runs every minute:
  - Query `reminders WHERE due_at <= now() AND sent = false`
  - Send the reminder template message
  - Mark `sent = true`

### Step 10.3 — 2h reminder with confirm/cancel buttons

- [ ] The 2h reminder template includes reply buttons: [✓ Attending] [✗ Cancel]
- [ ] If patient taps Cancel → appointment cancelled, slot freed, front desk notified

**Done when:** Book an appointment → receive confirmation immediately → receive reminder messages at the right times.

---

## Phase 11 — Reschedule & Cancel via WhatsApp
*Goal: patients can manage their bookings without calling*

### Step 11.1 — My Appointments flow

- [ ] "My appointments" menu option → list the patient's upcoming appointments as a list message
- [ ] Patient taps one → reply buttons: [Reschedule] [Cancel] [Back]

### Step 11.2 — Reschedule

- [ ] Patient picks reschedule → re-enters the date/slot picker (same doctor)
- [ ] New slot gets DB-locked
- [ ] On confirm: old appointment cancelled (reason = rescheduled), new appointment created
- [ ] Old slot freed, patients on any waitlist for old slot notified (future feature — skip for now)

### Step 11.3 — Cancel

- [ ] Patient picks cancel → reply buttons: [Yes, cancel] [No, keep it]
- [ ] On confirm: appointment status → `cancelled`
- [ ] Cancellation within 2 hours of appointment → blocked, bot routes to front desk

**Done when:** Patient can reschedule and cancel entirely via WhatsApp taps.

---

## Phase 12 — Emergency Leave (Staff-Triggered)
*Goal: when a doctor is suddenly unavailable, all affected patients are notified automatically*

### Step 12.1 — Emergency leave endpoint

- [ ] `POST /api/v1/doctors/{id}/schedule/emergency-leave`
  - Body: `{from_time, date}` — block all remaining slots from this time today
  - Fetch all `booked` appointments in that window
  - Cancel each with reason `doctor_unavailable`
  - Enqueue a WhatsApp notification to each affected patient

### Step 12.2 — Patient notification

- [ ] Template message: "We're sorry, Dr. [name] is unavailable [date]. Your appointment has been cancelled. Please tap below to rebook."
- [ ] Reply button: [Rebook] → re-enters the booking flow for the same department

### Step 12.3 — Wire into Retool

- [ ] "Emergency leave" button on Schedule Management screen in Retool
- [ ] Calls the endpoint above
- [ ] Shows count of affected patients and notification delivery status

**Done when:** Trigger emergency leave in Retool → all affected patients receive a WhatsApp notification within 1 minute.

---

## Phase 13 — React Admin Panel (Future)
*Migrate from Retool when: 5+ staff users, or need custom branding*

### Step 13.1 — Set up React project

- [ ] `npm create vite@latest frontend -- --template react-ts`
- [ ] Install: `tailwindcss`, `@tanstack/react-query`, `@tanstack/react-table`, `zustand`, `react-hook-form`, `zod`, `fullcalendar`

### Step 13.2 — Rebuild Retool screens in React

Same 6 screens as Retool, calling the same FastAPI endpoints:
- [ ] Appointments Dashboard (with FullCalendar day/week view)
- [ ] New Appointment (form)
- [ ] Doctor Management
- [ ] Schedule Management
- [ ] Patient Records
- [ ] Reports

### Step 13.3 — Add features not possible in Retool

- [ ] Real-time calendar updates (WebSocket: new bookings appear without refresh)
- [ ] Drag-to-reschedule on the calendar
- [ ] Custom hospital branding (logo, colours)
- [ ] Custom domain (`admin.cityhospital.com`)

### Step 13.4 — Deploy to Vercel

- [ ] Push `frontend/` to GitHub
- [ ] Connect repo to Vercel → auto-deploys on every push
- [ ] Set environment variable: `VITE_API_URL=https://your-app.railway.app`
- [ ] Point custom domain in Vercel dashboard

**Done when:** Staff use the React app at the hospital's domain instead of Retool.

---

## Summary

| Phase | What gets built | Milestone |
|---|---|---|
| 0 | Accounts, local setup | Dev environment ready |
| 1 | Database tables | Schema live in Supabase |
| 2 | FastAPI skeleton | `/docs` loads locally |
| 3 | Doctor & slot API | Slots visible as JSON |
| 4 | Booking API | No double-bookings confirmed |
| 5 | Auth (JWT) | Staff login works |
| 6 | Deploy to Railway | API live on internet |
| 7 | Retool admin panel | Staff can manage appointments |
| 8 | WhatsApp webhook | Messages received in logs |
| 9 | WhatsApp FSM | Full booking via WhatsApp |
| 10 | Confirmations + reminders | WhatsApp messages sent automatically |
| 11 | Reschedule & cancel | Patients self-serve via WhatsApp |
| 12 | Emergency leave | Staff cancel + notify in one click |
| 13 | React admin panel | Custom branded dashboard (future) |

---

## Open Questions (Decide Before the Relevant Phase)

| Question | Needed by |
|---|---|
| Which phone number for the WhatsApp bot? | Phase 8 |
| Which languages does the bot support at launch? | Phase 9 |
| What is the no-cancel window? (default: 2h before) | Phase 11 |
| How many days ahead can patients book? (default: 14) | Phase 9 |
| Should booking require consent acknowledgement on first message? | Phase 9 |
| Upgrade Supabase to Pro ($25/mo) before go-live to avoid pausing? | Phase 6 |
