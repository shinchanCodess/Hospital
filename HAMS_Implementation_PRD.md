# Implementation PRD
## Hospital Appointment Management System (HAMS) — MediBook

| Field | Value |
|---|---|
| **Document Version** | 1.0 |
| **Status** | Active |
| **Last Updated** | 2026-06-12 |
| **Scope** | 1 hospital, 1 department (v1) |
| **Parent PRD** | HospitalAppointmentSystem_PRD.md |
| **Admin Panel PRD** | AdminPanel_PRD.md |

---

## 1. What We Are Building

A hospital outpatient appointment booking system with two surfaces:

1. **WhatsApp chatbot** — patients book, reschedule, and cancel appointments via WhatsApp. No app to install.
2. **Admin panel** — hospital staff manage doctors, schedules, appointments, and patients via a web dashboard.

### Scope for v1
- 1 hospital
- 1 department
- Multiple doctors within that department
- WhatsApp as the only patient channel
- Retool as the admin panel (migrates to React later)

---

## 2. Tech Stack (All Decisions)

| Layer | Choice | Why | Cost |
|---|---|---|---|
| **Backend** | FastAPI (Python) | Simple, async, fast to build | Free (open source) |
| **Database** | Supabase (Postgres) | Managed, free tier, visual dashboard | Free |
| **Slot locking** | PostgreSQL `SELECT FOR UPDATE` | Enough for 1 hospital, no Redis needed | Free (included in Supabase) |
| **Background tasks** | FastAPI `BackgroundTasks` | Enough for v1 notifications, no RabbitMQ needed | Free |
| **WhatsApp** | Meta Cloud API | Official, free to use, pay per conversation | ~₹0.40–0.60/conversation |
| **Admin panel v1** | Retool | Zero frontend code, operational in days, free for 5 users | Free |
| **Admin panel v2** | React + TypeScript on Vercel | Full control, custom branding, free hosting | Free |
| **Backend deployment** | Railway | Git push → auto deploy, managed, no server maintenance | ~$5/month |

### What we are NOT using (and why)

| Skipped | Why skipped | When to add |
|---|---|---|
| Redis | Overkill for 1 hospital; Postgres handles slot locking | When going multi-hospital |
| RabbitMQ / Kafka | FastAPI BackgroundTasks is enough for v1 notification volume | When notification volume gets large |
| Kubernetes | Too complex to manage for a small team | Post v2 |
| Docker in production | Railway handles containers for you | If you move to a VPS |
| Native mobile app | WhatsApp is the patient channel | Future (PRD §14 F9) |

---

## 3. System Architecture

```
Patient (WhatsApp)
        │
        │  message
        ▼
Meta WhatsApp Cloud API
        │
        │  webhook (POST)
        ▼
┌───────────────────────────────────────────┐
│           FastAPI (Railway)               │
│                                           │
│  ┌─────────────┐   ┌──────────────────┐  │
│  │ WhatsApp    │   │ Admin REST API   │  │
│  │ Webhook     │   │ (JWT auth)       │  │
│  │ Handler     │   │                  │  │
│  └──────┬──────┘   └────────┬─────────┘  │
│         │                   │            │
│  ┌──────▼───────────────────▼─────────┐  │
│  │         App Modules                │  │
│  │  identity │ booking │ scheduling   │  │
│  │  catalog  │ notifications          │  │
│  │  conversation (WhatsApp FSM)       │  │
│  └──────────────────┬─────────────────┘  │
│                     │                    │
│         BackgroundTasks                  │
│         (send confirmations, reminders)  │
└─────────────────────┼────────────────────┘
                      │
                      ▼
            Supabase (Postgres)


Admin Staff (browser)
        │
        │  HTTPS
        ▼
┌───────────────────┐         ┌──────────────────┐
│  Retool (Phase 1) │   OR    │ React on Vercel  │
│  retool.com/...   │         │ (Phase 2)        │
└────────┬──────────┘         └────────┬─────────┘
         │ REST API calls               │ REST API calls
         └──────────────────────────────┘
                      │
                      ▼
             FastAPI (Railway)
                      │
                      ▼
             Supabase (Postgres)
```

---

## 4. WhatsApp Chatbot

### 4.1 How it works

Meta sends every patient message to your FastAPI backend as a webhook POST request. Your backend processes it, decides what to reply, and sends the reply back via the Meta API.

```
Patient types "Hi"
    → Meta sends POST /webhooks/whatsapp to your FastAPI
    → FastAPI looks up the patient's chat session
    → Determines the current state (new user / returning user)
    → Sends reply back via Meta API
    → Patient sees the reply in WhatsApp
```

### 4.2 Interactive Message Types

WhatsApp supports three types of interactive messages. The bot uses all three depending on the step:

| Type | How it looks | When to use | Limit |
|---|---|---|---|
| **List message** | A "Choose option" button → opens a scrollable menu | Main menu, doctor list, date list | Max 10 items |
| **Reply buttons** | 2–3 tappable buttons inline in the chat | Confirm/Cancel, Yes/No, Reschedule/Cancel/Back | Max 3 buttons |
| **Template message** | Pre-approved outbound message (with optional buttons) | Confirmations, reminders, emergency leave notices | Must be approved by Meta |

Patient taps — they never need to type a number.

### 4.3 Conversation Flow (Happy Path)

```
Patient: "Hi"
Bot:     "Welcome to City Hospital."
          [Choose option ▼]  ← list message button

          Patient taps → sees menu:
          ┌─────────────────────────┐
          │ 📅 Book appointment     │
          │ 📋 My appointments      │
          │ 🔄 Reschedule / Cancel  │
          │ 📞 Contact front desk   │
          └─────────────────────────┘

Patient taps: "Book appointment"

Bot:     "Booking for:"
          [Choose option ▼]

          ┌─────────────────────────┐
          │ Myself (Priya)          │
          │ Add new profile         │
          └─────────────────────────┘
         [new user → bot asks name, DOB, gender via text first]

Patient taps: "Myself (Priya)"

Bot:     "Choose a doctor:"
          [Choose option ▼]

          ┌─────────────────────────┐
          │ Dr. Mehta — ₹600        │
          │ Dr. Khan  — ₹800        │
          └─────────────────────────┘

Patient taps: "Dr. Mehta — ₹600"

Bot:     "Available dates:"
          [Choose option ▼]

          ┌─────────────────────────┐
          │ Mon 15 Jun              │
          │ Tue 16 Jun              │
          │ Wed 17 Jun              │
          │ Thu 18 Jun              │
          │ Fri 19 Jun              │
          └─────────────────────────┘

Patient taps: "Tue 16 Jun"

Bot:     "Available times on Tue 16 Jun:"
          [Choose option ▼]
                                          ← slot DB-locked on selection
          ┌─────────────────────────┐
          │ 10:00 AM                │
          │ 10:15 AM                │
          │ 11:30 AM                │
          └─────────────────────────┘

Patient taps: "10:15 AM"

Bot:     "Confirm your booking?
          👨‍⚕️ Dr. Mehta
          📅 Tue 16 Jun, 10:15 AM
          💰 ₹600"

          [✓ Confirm]  [✗ Cancel]   ← reply buttons

Patient taps: "✓ Confirm"

Bot:     "✅ Booked! Reference: HMS-3F2A
          We'll remind you 24h and 2h before.
          Send 'menu' anytime to manage your appointments."
         [confirmation sent, reminder jobs scheduled]
```

### 4.4 Message type used at each step

| Step | Message type | Why |
|---|---|---|
| Main menu | List message | 4 options, clean menu |
| Profile selection | List message | Multiple profiles possible |
| Doctor selection | List message | Up to 10 doctors |
| Date selection | List message | Up to 10 dates shown |
| Time slot selection | List message | Up to 10 slots shown |
| Confirm booking | Reply buttons | Only 2 choices (Confirm / Cancel) |
| Reschedule or Cancel | Reply buttons | Only 3 choices |
| Contact front desk options | Reply buttons or List | 2–4 choices |
| Confirmations / Reminders | Template message | Outbound, Meta pre-approval required |

### 4.5 Handling more than 10 items (pagination)

List messages are capped at 10 items. When there are more (e.g., many time slots):
- Show first 10 with a "More times ›" option at the bottom
- Patient taps "More times" → next 10 shown
- This is handled in the FSM as a `paginate` action

### 4.6 Other flows

| Flow | Trigger | Message type | What happens |
|---|---|---|---|
| Reschedule | Taps "Reschedule" from My Appointments | List messages | Same slot picker, old slot released |
| Cancel | Taps "Cancel" from My Appointments | Reply buttons (Confirm cancel / Back) | Appointment cancelled, slot freed |
| Contact front desk | Types "help" / "agent" / taps from menu | Reply buttons | Shows phone number or callback option |
| Emergency | Types "emergency", "chest pain", etc. | Plain text (immediate) | ER number shown, bypasses all menus |
| Session timeout | No reply for 10 minutes | Plain text | Friendly timeout message, fresh start on next message |
| Unrecognised text | Patient types free text the bot can't handle | Reply buttons | Re-prompts; after 3 times offers front desk |

Note: after a session timeout or unrecognised input, the bot always shows the main menu list message so the patient has clear options to tap.

### 4.7 Reminders

Sent automatically via FastAPI BackgroundTasks + Meta API (template messages, pre-approved by Meta):
- **24 hours before** — "Your appointment with Dr. Mehta is tomorrow at 10:15 AM. [View / Cancel]"
- **2 hours before** — "Reminder: Dr. Mehta today at 10:15 AM." with reply buttons: [✓ Confirm]  [✗ Cancel]

### 4.8 WhatsApp Setup Requirements

Before the bot works, you need:
1. A **Meta Business Account** (free)
2. A **WhatsApp Business Account (WABA)** linked to a phone number (free)
3. **Meta Cloud API access** (free, apply at developers.facebook.com)
4. **Message templates** pre-approved by Meta for confirmations and reminders (takes 1–3 days)
5. A **webhook URL** — your Railway FastAPI app's public URL

---

## 5. FastAPI Backend

### 5.1 Module structure

```
backend/
├── app/
│   ├── main.py                  # App entry point
│   ├── core/
│   │   ├── config.py            # Env vars (DB URL, WhatsApp token, JWT secret)
│   │   ├── database.py          # Supabase/Postgres connection
│   │   └── auth.py              # JWT creation and verification
│   ├── modules/
│   │   ├── identity/            # Users, OTP, sessions, login
│   │   ├── tenancy/             # Hospital settings, departments, holidays
│   │   ├── catalog/             # Doctors
│   │   ├── scheduling/          # Doctor schedules, slot generation, blocks
│   │   ├── booking/             # Appointment lifecycle, slot locking, audit
│   │   ├── notifications/       # WhatsApp/SMS/Email sending + reminders
│   │   └── conversation/        # WhatsApp webhook handler + FSM
│   └── tests/
├── migrations/                  # Alembic DB migration files
├── requirements.txt
└── .env.example
```

### 5.2 Key endpoints

```
# WhatsApp
POST  /webhooks/whatsapp          # Receives all patient messages from Meta

# Auth (admin staff login)
POST  /api/v1/auth/login
POST  /api/v1/auth/refresh

# Doctors
GET   /api/v1/doctors
POST  /api/v1/doctors
PATCH /api/v1/doctors/{id}

# Schedules
GET   /api/v1/doctors/{id}/schedule
PUT   /api/v1/doctors/{id}/schedule
POST  /api/v1/doctors/{id}/schedule/overrides

# Slots
GET   /api/v1/doctors/{id}/slots?date=YYYY-MM-DD

# Appointments
GET   /api/v1/appointments?from=&to=&status=&doctor_id=
POST  /api/v1/appointments                        (manual booking by staff)
POST  /api/v1/appointments/{id}/reschedule
POST  /api/v1/appointments/{id}/cancel
POST  /api/v1/appointments/{id}/check-in
POST  /api/v1/appointments/{id}/complete
GET   /api/v1/appointments/{id}/history

# Patients
GET   /api/v1/patients/{id}

# Hospital settings
GET   /api/v1/hospital/settings
PUT   /api/v1/hospital/settings
```

### 5.3 Slot locking (no-double-booking guarantee)

Two layers of protection:

**Layer 1 — Database row lock** (replaces Redis for v1):
```sql
SELECT * FROM appointments
WHERE doctor_id = ? AND slot_start_at = ?
FOR UPDATE SKIP LOCKED
```
If two requests arrive at the same millisecond, Postgres ensures only one proceeds.

**Layer 2 — Unique index** (final safety net):
```sql
CREATE UNIQUE INDEX uq_active_slot
  ON appointments (doctor_id, slot_start_at)
  WHERE status IN ('booked', 'checked_in', 'completed');
```
Even if the row lock is somehow bypassed, the DB rejects the second insert.

### 5.4 Appointment states

```
DRAFT → BOOKED → CHECKED_IN → COMPLETED
                     ↓               ↓
               CANCELLED         CANCELLED
BOOKED → NO_SHOW (auto, post-appointment grace period)
DRAFT  → EXPIRED (90-second soft-lock timeout)
```

---

## 6. Database (Supabase)

### 6.1 Core tables

```
hospitals           — hospital settings, timezone, working hours
departments         — department list (1 for v1)
doctors             — doctor profiles, fees, slot duration
doctor_schedules    — weekly recurring availability per doctor
doctor_schedule_overrides — date-specific blocks and overrides
users               — patients and staff (type column distinguishes them)
patient_profiles    — patient details (multiple profiles per phone number)
staff_users         — links users to roles
roles               — RBAC roles and permissions
appointments        — the core table; has the unique double-booking index
appointment_events  — immutable audit log of every state change
outbox              — transactional outbox for reliable notifications
notifications       — notification delivery tracking
chat_sessions       — WhatsApp FSM state per user
hospital_holidays   — declared holidays (auto-cancels appointments)
front_desk_config   — phone numbers, hours, handoff settings
contact_requests    — live handoff and callback tickets
```

### 6.2 Supabase features used

| Feature | How used |
|---|---|
| Postgres database | All data storage |
| Row-level security | Ensures one hospital cannot see another's data (ready for multi-tenant v2) |
| Supabase Studio | Visual dashboard for admin to inspect data during development |
| Automatic backups | Point-in-time recovery, handled by Supabase |
| Connection pooling | Supabase handles this — no PgBouncer setup needed |

---

## 7. Admin Panel

### 7.1 Phase 1 — Retool (build now)

Retool connects to your Supabase database and FastAPI backend. No React or HTML needed.

**Screens to build:**

| Screen | What staff can do |
|---|---|
| Appointments Dashboard | View all appointments by date/doctor/status; check-in, complete, cancel |
| New Appointment | Search or create patient; pick doctor, date, slot; confirm booking |
| Doctor Management | Add/edit/deactivate doctors |
| Schedule Management | Set weekly hours; block dates; emergency leave button |
| Patient Records | Search patients; view history; add internal notes |
| Reports | Bookings today/week/month; no-show count; channel mix |

**Auth:** Retool's built-in user management — invite staff by email.

**Rule:** All writes (create/cancel/reschedule) call your FastAPI endpoints. Reads can query Supabase directly. This keeps all business logic in one place.

**Deployment:** Hosted by Retool at `yourapp.retool.com`. Staff open a URL. No server needed.

**Cost:** Free for up to 5 staff users.

### 7.2 Phase 2 — React on Vercel (migrate when ready)

**Trigger to migrate** (any one of these):
- More than 5 staff need access
- Hospital wants custom branding / domain
- Need real-time calendar (new bookings appear without refresh)
- Retool cost exceeds build cost

**What React adds over Retool:**

| Feature | Retool | React |
|---|---|---|
| Real-time calendar | Manual refresh | WebSocket (instant) |
| Drag-to-reschedule | No | Yes |
| Custom branding | No | Full control |
| Custom domain | No | Yes (free on Vercel) |
| Offline support | No | Possible |
| Live handoff chat console | No | Yes |
| Unlimited staff users | $10/user/month | Free |

**Tech stack for React:**
- React 18 + TypeScript
- Vite (build tool)
- Tailwind CSS (styling)
- TanStack Query (data fetching)
- TanStack Table (appointment tables)
- FullCalendar (appointment calendar)
- React Hook Form + Zod (forms)
- Zustand (state management)
- Vercel (free hosting, auto-deploy from GitHub)

**Migration effort:** Frontend-only change. Same FastAPI endpoints. Same Supabase database. No backend work needed.

---

## 8. Deployment

### 8.1 Services and where they run

| Component | Platform | How to deploy |
|---|---|---|
| FastAPI backend | Railway | Connect GitHub repo; push to deploy |
| Postgres database | Supabase | Create project on supabase.com; get connection URL |
| Admin panel (Phase 1) | Retool | Create app on retool.com; connect to Supabase + FastAPI |
| Admin panel (Phase 2) | Vercel | Connect GitHub repo; push to deploy |

### 8.2 How deployment works in practice

```
You write code on your laptop
    │
    │  git push origin main
    ▼
GitHub (stores your code)
    │
    ├──→ Railway detects the push → rebuilds FastAPI → live in ~2 min
    └──→ Vercel detects the push  → rebuilds React  → live in ~1 min (Phase 2)

Supabase and Retool are always running — no deploy needed for them.
```

### 8.3 Environment variables

Your FastAPI app needs these secrets configured in Railway:

```
DATABASE_URL=postgresql://...        # From Supabase project settings
SUPABASE_URL=https://xxx.supabase.co
SUPABASE_KEY=...
JWT_SECRET=...                       # Random long string you generate
WHATSAPP_TOKEN=...                   # From Meta Developer Console
WHATSAPP_PHONE_NUMBER_ID=...         # From Meta Developer Console
WHATSAPP_VERIFY_TOKEN=...            # A string you choose for webhook verification
```

None of these go in your code — they're set in Railway's dashboard.

---

## 9. Cost Summary

| Service | Free tier | Paid (when you scale) |
|---|---|---|
| Supabase | Free (500MB, pauses after 1 week inactivity on free plan) | $25/month (Pro, no pausing) |
| Railway | Free trial, then ~$5/month | ~$5–20/month depending on usage |
| Retool | Free for 5 users | $10/user/month beyond 5 |
| Vercel (React, Phase 2) | Free forever for 1 developer | $20/month if team |
| WhatsApp Cloud API | Free to use | ~₹0.40–0.60 per conversation |

**Running cost for 1 small hospital:**
- During development: **~$0**
- After go-live: **~$30–50/month** (Supabase Pro + Railway + WhatsApp messages)

---

## 10. Build Order

Build one step at a time. Each step produces something you can see working.

| Step | What you build | How you verify it works |
|---|---|---|
| **1** | Supabase project + core tables | Open Supabase Studio and see the tables |
| **2** | FastAPI skeleton + DB connection | Hit `localhost:8000/docs` in browser |
| **3** | Doctor and slot listing API | See available slots as JSON in browser |
| **4** | Booking API (with slot locking) | Book a slot via FastAPI's `/docs` UI |
| **5** | Auth (JWT login for staff) | Log in via `/api/v1/auth/login`, get a token |
| **6** | Deploy FastAPI to Railway | Hit your Railway URL from the internet |
| **7** | Retool admin panel | Staff can view and create appointments |
| **8** | WhatsApp webhook (receive messages) | Send "Hi" on WhatsApp, see it in FastAPI logs |
| **9** | WhatsApp FSM (booking flow) | Book an appointment end-to-end via WhatsApp |
| **10** | Confirmation + reminder messages | Receive WhatsApp confirmation after booking |
| **11** | Reschedule and cancel flows | Reschedule via WhatsApp |
| **12** | Emergency leave (staff) | Trigger from Retool; patients get notified |
| **13** | React admin panel (Phase 2) | When Retool limits are hit |

---

## 11. What Is Explicitly Out of Scope for v1

These are not being built now. They are in the original PRD as future enhancements.

- Multi-hospital / multi-department
- Payment gateway
- EMR / EHR integration
- Insurance / TPA
- Native mobile app
- AI triage or symptom checker
- Telemedicine / video calls
- Doctor analytics dashboard
- Redis (slot locking handled by Postgres)
- RabbitMQ / Kafka (notifications handled by FastAPI BackgroundTasks)
- Kubernetes (Railway handles deployment)

---

## 12. Open Questions

| # | Question | Decision needed before |
|---|---|---|
| OQ1 | Which WhatsApp phone number to use for the bot? | Step 8 (WhatsApp webhook) |
| OQ2 | What languages does the bot support at launch? | Step 9 (WhatsApp FSM) |
| OQ3 | What is the no-cancel window? (default: 2h before appointment) | Step 9 |
| OQ4 | How many days ahead can patients book? (default: 14 days) | Step 9 |
| OQ5 | Upgrade Supabase to Pro plan before go-live? (avoids pausing) | Step 6 (Railway deploy) |

---

*End of document.*
