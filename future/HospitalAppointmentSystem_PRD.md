# Product Requirements Document (PRD)
## Hospital Appointment Management System (HAMS)

| Field | Value |
|---|---|
| **Document Version** | 1.0 |
| **Status** | Draft for Engineering / Design / Stakeholder Review |
| **Owner** | Product Management |
| **Last Updated** | 2026-05-07 |
| **Target Audience** | Engineering, Design, PMO, Investors, Hospital Operations |
| **Codename** | "MediBook" |

---

## 1. Executive Summary

The Hospital Appointment Management System (HAMS) is a unified platform that enables outpatient appointment booking, rescheduling, cancellation, and management through two primary surfaces:

1. **A WhatsApp-based conversational chatbot** for patients (the primary patient channel in markets where WhatsApp dominates messaging — India, LATAM, MENA, SEA).
2. **A web-based admin dashboard** for hospital staff (front-desk operators, schedulers, doctors, hospital administrators).

The platform replaces phone-based and walk-in scheduling with a 24×7 self-serve channel for patients while giving hospital staff a real-time operational console. The system is designed from day one with multi-tenant SaaS expansion in mind, enabling future onboarding of additional hospitals, clinics, and chains without architectural rewrites.

**Core value proposition:**
- Patients book in their preferred language without installing apps or learning new UIs.
- Hospital staff get a single source of truth for schedules, doctor availability, and patient records.
- The hospital reduces no-shows via automated reminders and recovers staff hours from manual phone scheduling.

**Business outcomes (target, 12 months post-launch):**
- 60% of total appointment volume migrated to self-serve WhatsApp channel.
- ≥30% reduction in no-show rate through reminder pipeline.
- Front-desk staff time reduction of 40% on scheduling tasks.
- Net Promoter Score (NPS) ≥50 from patient survey post-visit.

---

## 2. Problem Statement

### 2.1 Patient pain points
- Booking by phone requires calling within hospital working hours; lines are often busy.
- Patients lack visibility into doctor availability and have to settle for whatever the operator offers.
- Reminders are inconsistent; missed appointments waste both patient and clinician time.
- Language barriers exist when front-desk staff cannot speak the patient's preferred language.
- Rescheduling and cancellation typically require another phone call.

### 2.2 Hospital pain points
- Front desk is the bottleneck: every booking, change, or cancellation routes through them.
- Double-bookings happen because schedules live in spreadsheets or paper diaries.
- Doctor schedule changes (emergency leave, surgery overruns) propagate slowly to affected patients.
- No unified view of doctor utilization, no-show rate, or department-level demand.
- Manual workflows make it hard to scale to multi-doctor or multi-location operations.

### 2.3 Why now
- WhatsApp Business Platform (Cloud API) has matured to support menu-driven interactive flows, reliable delivery, and template messaging at predictable costs.
- Cloud infrastructure (managed Postgres, Redis, message brokers) makes real-time slot orchestration feasible at small-hospital cost points.
- Indian DPDP Act (2023) and global health data regulations are pushing hospitals to adopt digital systems with auditable workflows, which is now table-stakes.

---

## 3. Goals and Non-Goals

### 3.1 Goals (in scope for v1)
- **G1.** Provide a multilingual WhatsApp chatbot for booking, rescheduling, and cancelling outpatient appointments.
- **G2.** Provide a web admin dashboard for staff to manage doctors, schedules, appointments, and patients.
- **G3.** Guarantee no double-booking of any doctor/time slot under concurrent load.
- **G4.** Send automated booking confirmations and pre-appointment reminders.
- **G5.** Maintain a complete audit log of every appointment state transition.
- **G6.** Operate with 99.5% availability for the booking surface during hospital hours.
- **G7.** Build the data model and tenancy layer such that multi-hospital SaaS rollout is an operational change, not an architectural rewrite.

### 3.2 Non-Goals (out of scope for v1)
- **NG1.** Inpatient admissions, bed management, or ward scheduling.
- **NG2.** Electronic Medical Records (EMR/EHR) authoring — prescriptions, lab orders, clinical notes.
- **NG3.** Payment gateway integration (consultation fees collected at hospital).
- **NG4.** Insurance / TPA claim processing.
- **NG5.** Native mobile apps (iOS/Android). WhatsApp is the patient channel.
- **NG6.** AI symptom triage / clinical recommendations.
- **NG7.** Telemedicine / video consultation rooms.

These are tracked in §14 Future Enhancements.

---

## 4. User Personas

### 4.1 Patient personas

**P1 — Priya, 34, working professional**
- Books appointments for herself and her parents.
- Uses WhatsApp daily; has never used the hospital website.
- Wants minimum interaction; values reminders.
- Often books outside hospital hours (evening, weekend).

**P2 — Ramesh, 67, retired**
- Has multiple chronic conditions; visits 2–3 times a month.
- Limited English literacy; comfortable in regional language.
- May abandon flows if too many steps; prefers numbered menus over free text.

**P3 — Anita, caregiver for an elderly parent**
- Books on behalf of someone else; the patient and the WhatsApp number do not match.
- Needs to manage multiple patient profiles under one phone number.

### 4.2 Hospital staff personas

**S1 — Front-desk operator**
- Primary admin console user. Creates manual/walk-in bookings, handles phone callers, manages cancellations.
- Needs fast keyboard-first workflows. Visibility into today/tomorrow.

**S2 — Department scheduler / supervisor**
- Configures doctor schedules, blocks dates, adds emergency leave.
- Manages waitlists when popular doctors are full.

**S3 — Hospital administrator**
- Configures hospital-wide settings: working hours, holidays, departments, branding.
- Manages staff users and RBAC roles.
- Reviews KPIs and audit logs.

**S4 — Doctor (read-mostly user)**
- Views own daily/weekly schedule.
- Marks self unavailable for emergencies.
- Does not handle booking workflows.

---

## 5. Functional Requirements

### 5.1 Patient (WhatsApp) requirements

**FR-P1. Onboarding & identity**
- FR-P1.1: First-time users registering via mobile number trigger an OTP verification (6-digit, 5-minute TTL, max 5 attempts per number per hour).
- FR-P1.2: After OTP success, the chatbot collects: full name, date of birth, gender, preferred language, optional email.
- FR-P1.3: Returning users on a known WhatsApp number skip OTP and go directly to the main menu (session-based silent re-auth).
- FR-P1.4: Support multiple patient profiles linked to a single mobile number (e.g., a caregiver booking for parents — see persona P3). Profile selection is a menu step.

**FR-P2. Discovery**
- FR-P2.1: Show list of departments (paginated to fit WhatsApp interactive list size limits).
- FR-P2.2: Within a department, show doctors with name, qualification, and consultation fee.
- FR-P2.3: For a chosen doctor, show available date options for the next N days (configurable per hospital, default 14).
- FR-P2.4: For a chosen date, show available time slots in the user's local timezone, in the user's preferred language.

**FR-P3. Booking**
- FR-P3.1: When a user selects a slot, the system places a soft-lock on the slot for 90 seconds (configurable). During this window, no other user can book it.
- FR-P3.2: Confirmation step shows a summary (doctor, department, date/time, fee, location) and asks the user to confirm.
- FR-P3.3: On confirm, the booking is committed atomically and a confirmation message with a booking reference is sent.
- FR-P3.4: If the soft-lock expires during user deliberation, the bot informs the user and asks to re-pick a slot.

**FR-P4. Reschedule**
- FR-P4.1: User can list upcoming bookings and pick one to reschedule.
- FR-P4.2: Rescheduling presents the same slot picker as new booking, optionally restricted to the same doctor.
- FR-P4.3: Rescheduling within X hours of the appointment (default 2h) is blocked and routed to staff.

**FR-P5. Cancel**
- FR-P5.1: User can cancel any upcoming booking that is not within the no-cancel window.
- FR-P5.2: Cancellation requires a reason (free text or short menu) for analytics.

**FR-P6. Conversational quality**
- FR-P6.1: Each conversational state has a recognized "menu" / "back" / "cancel" command.
- FR-P6.2: Invalid inputs are met with a polite re-prompt that re-shows valid options. After 3 consecutive invalid inputs, the bot offers to connect to the front desk (see FR-P8).
- FR-P6.3: Sessions idle for more than 10 minutes (configurable) are timed out; the user receives a friendly "session expired" message on next interaction.
- FR-P6.4: A "Contact front desk" option is available at every step — see FR-P8 for the full provision.

**FR-P7. Localization**
- FR-P7.1: At least 3 launch languages (default: English, Hindi, one regional). Adding a new language is a content-only change, no code change.
- FR-P7.2: Language preference is stored per user profile.

**FR-P8. Contact hospital front desk**

The patient can reach a human at any point in the conversation. This is the explicit escape hatch from automation — for users who are confused, who hit an edge case the bot cannot resolve, or who simply prefer to talk to a person.

- **FR-P8.1 — Always-available entry points.** "Contact front desk" appears as:
  - Option in the main menu.
  - A reserved keyword (`help`, `agent`, `staff`, `desk`, plus localized equivalents) recognized in *any* conversational state.
  - Auto-offered after 3 consecutive invalid inputs (FR-P6.2) or when the bot detects an intent it cannot handle.
- **FR-P8.2 — Hospital-configured contact methods.** Per-hospital configuration in the admin panel exposes one or more of:
  - **Call** — show the front-desk phone number(s) as a tap-to-call link, with calling-hours displayed in the patient's locale and timezone.
  - **In-chat handoff** — the chat session is transferred to a live staff agent (see FR-A13). The bot enters a "handoff" state and stops auto-responding.
  - **Callback request** — outside calling hours (or always, if the hospital prefers), the patient submits a short form (preferred time window + reason). A ticket is created in the staff inbox.
  - **WhatsApp message to a shared inbox** — the message is routed to the hospital's shared WhatsApp Business inbox (the same one used for FR-A13).
- **FR-P8.3 — Calling-hours awareness.** The bot displays the front-desk's current open/closed status before showing the phone number. If outside hours, the bot defaults to offering callback request and avoids surfacing a number that won't be answered.
- **FR-P8.4 — Context handover.** When a handoff or callback is initiated, the system attaches a structured context payload: patient profile, language preference, last 10 chat turns, current FSM state, and any in-progress booking draft. Staff see this immediately on opening the ticket — the patient never has to repeat themselves.
- **FR-P8.5 — Handoff lifecycle.** A handoff has an explicit lifecycle: `requested → assigned → active → resolved | abandoned`. While `active`, the bot does not auto-respond except for the reserved keyword `bot` (return to automated flow) or `end` (close handoff).
- **FR-P8.6 — SLA & visibility.** Each contact channel has a configurable response-time SLA (default: handoff 5 min during hours, callback 4 hours). Breached SLAs raise a staff dashboard alert. The patient is told the realistic wait time up front, not a generic "we'll get back to you."
- **FR-P8.7 — Staff-initiated handback.** Staff can hand the conversation back to the bot at any point (e.g., once they've resolved a confusion and the patient is ready to book). The FSM resumes from a known-safe state, not where the bot left off — so no zombie state transitions.
- **FR-P8.8 — Audit trail.** Every handoff, callback request, and front-desk-number reveal is recorded with timestamp, channel, and resolution. This feeds the metric in §20 ("automation deflection rate") and protects the hospital in disputes ("the patient said they tried to reach us").
- **FR-P8.9 — Emergency clause.** The bot must never claim to handle medical emergencies. Any message containing emergency keywords (configurable per language: `emergency`, `chest pain`, `bleeding`, etc.) immediately surfaces the hospital emergency number and the national emergency number, ahead of any other menu — irrespective of current FSM state. This bypasses normal handoff and is logged separately.

### 5.2 Admin dashboard requirements

**FR-A1. Doctor management**
- Create, edit, deactivate doctors. Assign to departments.

**FR-A2. Schedule configuration**
- FR-A2.1: Per doctor, configure recurring weekly availability (e.g., Mon/Wed/Fri 10:00–13:00, Tue/Thu 16:00–19:00).
- FR-A2.2: Configure slot duration per doctor (e.g., 15 min).
- FR-A2.3: Configure max parallel patients per slot (default 1 — but supports >1 for shared rooms).
- FR-A2.4: Override recurring schedule on specific dates (e.g., "this Friday only, available 14:00–17:00").

**FR-A3. Time blocks and leave**
- FR-A3.1: Block individual slots (e.g., a 30-min coffee break).
- FR-A3.2: Block full days (planned leave).
- FR-A3.3: Block date ranges (vacation).
- FR-A3.4: "Emergency leave" — instant block of remaining slots; system auto-notifies all affected booked patients (FR-A6) and offers reschedule.

**FR-A4. Appointments view**
- FR-A4.1: Calendar views: day, week, month, by-doctor, by-department.
- FR-A4.2: Quick filters: status (booked/checked-in/completed/cancelled/no-show), doctor, department, source (online/offline).
- FR-A4.3: Per-appointment detail panel with full state history.

**FR-A5. Manual / offline bookings**
- FR-A5.1: Front-desk can create a booking on behalf of a patient (phone or walk-in).
- FR-A5.2: System enforces the same uniqueness/concurrency rules — offline booking cannot conflict with an online booking and vice versa (single source of truth).

**FR-A6. Modify / cancel**
- Staff can reschedule or cancel any appointment. Doing so triggers patient notification.

**FR-A7. Patient records (lightweight)**
- View patient profile, contact info, appointment history.
- Merge duplicate patients (data hygiene).
- Add internal notes (staff-only, not visible to patient).

**FR-A8. Notifications inbox**
- Real-time feed of new bookings, cancellations, and schedule changes for the staff member's scope.

**FR-A9. Waitlist**
- FR-A9.1: When a doctor's slots are full, patient can opt into a waitlist.
- FR-A9.2: When a slot frees (cancellation, rescheduling away), the waitlist is notified in FIFO order with a soft-lock window to claim it.

**FR-A10. Hospital configuration**
- Departments, working hours, public holidays, hospital metadata (address, contact, branding).

**FR-A11. RBAC**
- Built-in roles: Super Admin, Hospital Admin, Scheduler, Front Desk, Doctor, Read-Only Auditor.
- Custom roles supported (matrix of resource × action).

**FR-A12. Audit log view**
- Searchable, filterable log of every state-changing action with actor, timestamp, before/after.

**FR-A13. Front-desk contact console (live handoff & callbacks)**

The staff-side counterpart to FR-P8. A dedicated console where front-desk staff handle patients who escaped the bot.

- FR-A13.1: **Unified inbox** of incoming patient contact requests across channels: live handoffs, callback requests, after-hours messages. Sorted by SLA urgency (closest-to-breach first), filterable by channel/department/language.
- FR-A13.2: **Pickup & assignment.** Staff claim a request with one click; system marks the request `assigned` and prevents another agent from picking it up (Redis lock, 30s grace before auto-release if the agent goes idle). Supervisors can reassign.
- FR-A13.3: **Conversation view.** When a handoff is claimed, the agent sees the prior bot conversation in full, plus the structured context (FR-P8.4). The agent replies through the same WhatsApp number — patient experience is seamless.
- FR-A13.4: **Quick actions.** The console exposes booking actions inline: search patient, pick doctor/slot, create/reschedule/cancel — without leaving the chat. Every action triggers the same audit and notification path as a direct admin booking.
- FR-A13.5: **Canned responses & templates** in the patient's preferred language, with merge fields (patient name, doctor, date).
- FR-A13.6: **Handback to bot** with one click (FR-P8.7).
- FR-A13.7: **Resolution tagging.** On close, the agent picks a resolution code (booked, rescheduled, cancelled, query-resolved, escalated, abandoned) — feeds analytics on what the bot is failing at.
- FR-A13.8: **SLA dashboard.** Real-time view of open requests vs. SLA, agent response time distribution, and after-hours backlog.
- FR-A13.9: **Working-hours configuration.** Front-desk hours, holidays, and on-call routing rules are managed here. Drives FR-P8.3 (the patient-side calling-hours display).

### 5.3 System-wide requirements

**FR-S1. Concurrency safety**
- Booking the same slot from two channels concurrently must result in exactly one success.

**FR-S2. Reminders**
- Configurable reminder windows (default: 24h before, 2h before).
- Patient-confirmed reminders ("reply 1 to confirm, 2 to cancel") update appointment state.

**FR-S3. Notification fallback chain**
- WhatsApp → SMS → Email (priority order configurable).

**FR-S4. Audit log**
- Every state transition is appended to an immutable log. See §10 state machine.

**FR-S5. Holidays & hospital closure**
- A declared holiday automatically removes its slots from availability and cancels any pre-existing bookings on that day with patient notification.

---

## 6. Non-Functional Requirements

| Category | Requirement |
|---|---|
| **Availability** | 99.5% during hospital working hours; 99.0% overall. |
| **Performance** | Slot listing API p95 ≤ 300 ms; booking commit p95 ≤ 500 ms; chatbot reply p95 ≤ 2 s end-to-end. |
| **Scalability** | Handle 100 concurrent active bookings, 10k bookings/day per hospital, 100 hospitals on a single deployment by v2. |
| **Concurrency** | Zero double-bookings under simulated 1000 concurrent attempts on the same slot. |
| **Data integrity** | All financial-equivalent state changes (bookings, cancellations) are transactional. |
| **Security** | TLS 1.2+ in transit; AES-256 at rest; PII column-level encryption; OWASP Top-10 compliance verified by external pentest before GA. |
| **Compliance** | DPDP Act (India) compliance; HIPAA-aligned controls for future US expansion. |
| **Auditability** | All admin actions retained for 7 years (statutory minimum in healthcare). |
| **Recoverability** | RPO ≤ 15 min; RTO ≤ 4 hours. |
| **Localization** | UTF-8 everywhere; right-to-left support held in design system for future Arabic. |
| **Accessibility** | Admin dashboard meets WCAG 2.1 AA. |
| **Observability** | Structured logs, distributed tracing, RED + USE metrics on every service. |

---

## 7. System Architecture Overview

### 7.1 Architectural style
Modular monolith for v1 with clearly delineated bounded contexts that map cleanly to future microservices. Event-driven where notifications, reminders, and cross-cutting workflows are concerned.

Rationale: a true microservices topology in v1 introduces operational overhead (distributed tracing, schema evolution, network failure modes) that a small team cannot afford while still discovering the domain. Bounded-context modules within a single deployable allow the same logical separation without the operational tax. When a module's deploy cadence, scaling profile, or team ownership diverges, it gets extracted.

### 7.2 Bounded contexts (modules)

| Module | Responsibility |
|---|---|
| **Identity** | Users (patients + staff), OTP, sessions, RBAC. |
| **Tenancy** | Hospitals, departments, working hours, holidays, branding. |
| **Catalog** | Doctors, departments, specializations, fees. |
| **Scheduling** | Doctor schedules, slot generation, blocks, leaves. |
| **Booking** | Appointment lifecycle, slot locking, conflict resolution, audit log. |
| **Waitlist** | Queue management, slot-vacancy notifications. |
| **Notifications** | Channel-agnostic dispatch (WhatsApp/SMS/Email), retry, fallback. |
| **Conversation** | Chatbot state machine, intent routing, localization. |
| **Reporting** | KPIs, dashboards, audit log queries. |

### 7.3 High-level component diagram (textual)

```
                 ┌────────────────────┐                ┌────────────────────┐
                 │  WhatsApp Cloud    │                │   Admin Browser    │
                 │       API          │                │    (React SPA)     │
                 └─────────┬──────────┘                └─────────┬──────────┘
                           │ webhook                             │ HTTPS
                           ▼                                     ▼
                ┌──────────────────────┐             ┌────────────────────────┐
                │ WhatsApp Webhook     │             │   Admin BFF (REST)     │
                │ Ingress (idempotent) │             │   AuthN: JWT + RBAC    │
                └──────────┬───────────┘             └───────────┬────────────┘
                           │                                     │
                           ▼                                     ▼
                ┌──────────────────────────────────────────────────────────────┐
                │                   Application Layer (modular monolith)        │
                │                                                              │
                │   Conversation │ Booking │ Scheduling │ Identity │ Notif    │
                │       │           │           │           │         │       │
                └───────┼───────────┼───────────┼───────────┼─────────┼───────┘
                        │           │           │           │         │
                        ▼           ▼           ▼           ▼         ▼
                ┌──────────────┐ ┌──────────┐ ┌──────────┐ ┌──────────────┐
                │  PostgreSQL  │ │  Redis   │ │ Outbox / │ │ Object store │
                │ (primary +   │ │  cache + │ │ Event bus│ │ (audit dumps,│
                │  read repl.) │ │  locks   │ │ (Kafka / │ │ exports)     │
                │              │ │          │ │ RabbitMQ)│ │              │
                └──────────────┘ └──────────┘ └─────┬────┘ └──────────────┘
                                                   │
                                                   ▼
                                       ┌────────────────────┐
                                       │ Notification       │
                                       │ Workers (consumers)│
                                       │  → WhatsApp / SMS /│
                                       │    Email           │
                                       └────────────────────┘
```

### 7.4 Slot locking strategy

Two-layer protection:

1. **Optimistic Redis lock** at the moment a user picks a slot (`SET slot:{id} {sessionId} NX EX 90`). This stops UI-level races without touching the DB.
2. **Database-level uniqueness** as the final authority: a unique partial index on `(doctor_id, slot_start_at) WHERE status IN ('booked','checked_in','completed')`. Even if Redis is lost or bypassed, the DB will reject the second insert.

Booking commit happens in a transaction:
- Verify Redis lock is still held by this session.
- Insert into `appointments` with the unique constraint.
- Append to `appointment_events` (audit).
- Enqueue notification via outbox (in same transaction → exactly-once delivery semantics).
- COMMIT, then release the Redis lock.

This belt-and-suspenders approach is required because Redis is not a safety boundary on its own (network partitions, eviction, restarts).

### 7.5 Real-time slot updates

For the admin dashboard, real-time slot availability uses **WebSocket** (server push) on the active calendar view. Patient channel is conversational and does not need persistent push — fresh availability is fetched on demand each time a slot picker is shown. This keeps WhatsApp interaction stateless and avoids holding sockets per chat session.

### 7.6 Notification pipeline

```
Booking module
   │
   ▼
INSERT into outbox table  ← same DB transaction as the booking
   │
   ▼ (relay polls + publishes)
Event bus (Kafka topic: notifications.requested)
   │
   ▼
Notification dispatcher
   ├─→ WhatsApp adapter
   ├─→ SMS adapter (fallback)
   └─→ Email adapter (fallback)
   │
   ▼
On failure → DLQ + scheduled retry (exponential backoff: 30s, 2m, 10m, 1h, 6h)
On terminal failure → alert + persisted in `notification_failures`
```

The **transactional outbox** pattern guarantees that "the booking happened" and "a notification was queued for it" cannot diverge.

### 7.7 Multi-tenancy

- Single shared database, per-row `hospital_id` foreign key on every domain table.
- Row-level security policies in Postgres scoped by session-set `hospital_id`.
- All API requests carry tenant context derived from JWT.
- Schema-per-tenant remains an option for premium isolation tier later — design today does not foreclose that path.

---

## 8. Database Design Suggestions

A relational store (Postgres) is the right primary. Domain has strong invariants (no double-booking, foreign-key consistency), modest scale, and reporting needs that benefit from SQL.

Below are the headline tables. Indexes and constraints are called out where they matter for correctness.

### 8.1 Core tables

```sql
-- Tenancy
hospitals (
  id UUID PK,
  name TEXT,
  timezone TEXT,             -- e.g. "Asia/Kolkata"
  working_hours JSONB,       -- per-weekday open/close
  metadata JSONB,
  created_at, updated_at
)

departments (
  id UUID PK,
  hospital_id UUID FK,
  name TEXT,
  active BOOLEAN
)
INDEX (hospital_id)

-- Catalog
doctors (
  id UUID PK,
  hospital_id UUID FK,
  department_id UUID FK,
  full_name TEXT,
  qualifications TEXT,
  consultation_fee NUMERIC,
  default_slot_minutes INT,
  active BOOLEAN
)
INDEX (hospital_id, department_id)

-- Scheduling
doctor_schedules (
  id UUID PK,
  doctor_id UUID FK,
  weekday SMALLINT,          -- 0..6
  start_time TIME,
  end_time TIME,
  effective_from DATE,
  effective_to DATE NULL,
  slot_minutes INT
)

doctor_schedule_overrides (
  id UUID PK,
  doctor_id UUID FK,
  date DATE,
  start_time TIME NULL,
  end_time TIME NULL,
  is_blocked BOOLEAN,        -- TRUE = unavailable for whole window
  reason TEXT
)
INDEX (doctor_id, date)

-- Identity
users (
  id UUID PK,
  hospital_id UUID FK NULL,  -- NULL for super-admins
  type TEXT,                 -- 'patient' | 'staff'
  phone TEXT,
  email TEXT,
  created_at
)
UNIQUE (hospital_id, phone) WHERE type = 'patient'

patient_profiles (
  id UUID PK,
  primary_user_id UUID FK,   -- the WhatsApp owner
  full_name TEXT,
  dob DATE,
  gender TEXT,
  preferred_language TEXT,
  relation_to_user TEXT      -- 'self' | 'father' | 'child' | etc
)

staff_users (
  id UUID PK references users(id),
  role_id UUID FK
)

roles (id UUID PK, name TEXT, permissions JSONB)

-- Booking
appointments (
  id UUID PK,
  hospital_id UUID FK,
  doctor_id UUID FK,
  patient_profile_id UUID FK,
  slot_start_at TIMESTAMPTZ,
  slot_end_at TIMESTAMPTZ,
  status TEXT,               -- see state machine
  source TEXT,               -- 'whatsapp' | 'admin' | 'walk_in'
  created_by UUID,
  cancel_reason TEXT,
  version INT DEFAULT 0      -- optimistic concurrency
)
-- The critical constraint:
CREATE UNIQUE INDEX uq_active_slot
  ON appointments (doctor_id, slot_start_at)
  WHERE status IN ('booked','checked_in','completed');

INDEX (hospital_id, slot_start_at)
INDEX (patient_profile_id, slot_start_at DESC)

appointment_events (
  id BIGSERIAL PK,
  appointment_id UUID FK,
  event_type TEXT,           -- created, rescheduled, cancelled, ...
  actor_id UUID,
  actor_type TEXT,           -- patient | staff | system
  payload JSONB,             -- before/after diff
  occurred_at TIMESTAMPTZ
)
INDEX (appointment_id, occurred_at)

-- Waitlist
waitlist_entries (
  id UUID PK,
  doctor_id UUID FK,
  patient_profile_id UUID FK,
  desired_date DATE,
  desired_window TSRANGE,
  status TEXT,               -- waiting | offered | claimed | expired
  position INT,
  created_at
)

-- Notifications (transactional outbox)
outbox (
  id BIGSERIAL PK,
  aggregate_type TEXT,
  aggregate_id UUID,
  event_type TEXT,
  payload JSONB,
  created_at TIMESTAMPTZ,
  published_at TIMESTAMPTZ NULL
)
INDEX (published_at) WHERE published_at IS NULL

notifications (
  id UUID PK,
  recipient_user_id UUID,
  channel TEXT,              -- whatsapp | sms | email
  template_id TEXT,
  status TEXT,               -- queued | sent | failed | delivered | read
  attempt_count INT,
  last_error TEXT,
  related_appointment_id UUID NULL,
  created_at, updated_at
)
INDEX (status, updated_at)

-- Conversation state
chat_sessions (
  id UUID PK,
  user_id UUID FK,
  state TEXT,                -- FSM state name
  context JSONB,             -- collected slot picks, in-progress data
  last_seen_at TIMESTAMPTZ,
  expires_at TIMESTAMPTZ
)
INDEX (user_id)

-- Holidays / closures
hospital_holidays (
  id UUID PK,
  hospital_id UUID FK,
  date DATE,
  description TEXT
)
UNIQUE (hospital_id, date)

-- Front-desk contact (FR-P8 / FR-A13)
front_desk_config (
  hospital_id UUID PK FK,
  phone_numbers JSONB,            -- [{label, e164, departments?}]
  hours JSONB,                    -- per-weekday open/close (front-desk hours,
                                  -- distinct from clinical working_hours)
  channels_enabled JSONB,         -- {call, in_chat, callback, message}
  handoff_sla_minutes INT,
  callback_sla_hours INT,
  emergency_keywords JSONB,       -- per-language arrays
  emergency_numbers JSONB
)

contact_requests (
  id UUID PK,
  hospital_id UUID FK,
  patient_profile_id UUID FK,
  channel TEXT,                   -- handoff | callback | message
  status TEXT,                    -- requested | assigned | active | resolved | abandoned
  assigned_to UUID NULL,          -- staff_users.id
  context JSONB,                  -- last N turns, FSM state, booking draft
  resolution_code TEXT NULL,      -- booked | rescheduled | cancelled | query_resolved | escalated | abandoned
  sla_due_at TIMESTAMPTZ,
  requested_at, assigned_at, resolved_at TIMESTAMPTZ
)
INDEX (hospital_id, status, sla_due_at)
INDEX (patient_profile_id, requested_at DESC)
```

### 8.2 Slot generation

Slots are **derived**, not stored. Storing every potential slot row inflates the DB and makes schedule changes painful to apply retroactively. The booking module computes available slots at query time from `doctor_schedules` minus `doctor_schedule_overrides` minus `appointments(active) WHERE doctor_id = ? AND slot_start_at BETWEEN ?`. Results are cached in Redis with a short TTL (30 s) keyed by `(doctor_id, date)`. The cache is invalidated on any write to schedules, overrides, or active appointments for that doctor/date.

### 8.3 Audit retention & partitioning

`appointment_events` and `notifications` grow linearly with traffic and are append-mostly. Partition them by month from day one. Old partitions are detached and archived to object storage after retention windows (events: 7 years; notifications: 1 year).

---

## 9. API Design Suggestions

REST over HTTPS for synchronous endpoints. JSON request/response. JWT auth for the admin BFF; signed webhook secret for WhatsApp ingress.

### 9.1 Public chatbot interface

There is no public REST surface for patients — everything flows through the WhatsApp webhook. The webhook handler is internal:

```
POST /webhooks/whatsapp
  - signature-verified
  - idempotent on (waba_message_id)
  - dispatches to Conversation module
```

### 9.2 Admin BFF (representative endpoints)

```
# Auth
POST   /api/v1/auth/login                         {email, password}
POST   /api/v1/auth/refresh

# Doctors
GET    /api/v1/doctors?department_id=...
POST   /api/v1/doctors
PATCH  /api/v1/doctors/{id}
DELETE /api/v1/doctors/{id}

# Schedules
GET    /api/v1/doctors/{id}/schedule
PUT    /api/v1/doctors/{id}/schedule              (replaces recurring schedule)
POST   /api/v1/doctors/{id}/schedule/overrides    (block/unblock specific dates)

# Slots
GET    /api/v1/doctors/{id}/slots?date=YYYY-MM-DD

# Appointments
GET    /api/v1/appointments?from=&to=&status=&doctor_id=
POST   /api/v1/appointments                       (manual booking)
POST   /api/v1/appointments/{id}/reschedule
POST   /api/v1/appointments/{id}/cancel
POST   /api/v1/appointments/{id}/check-in
POST   /api/v1/appointments/{id}/complete
GET    /api/v1/appointments/{id}/history

# Patients
GET    /api/v1/patients/{id}
POST   /api/v1/patients/merge

# Waitlist
GET    /api/v1/waitlist?doctor_id=
POST   /api/v1/waitlist
DELETE /api/v1/waitlist/{id}

# Hospital configuration
GET/PUT /api/v1/hospital/settings
GET/POST/DELETE /api/v1/hospital/holidays
GET/POST/DELETE /api/v1/departments

# Notifications
GET    /api/v1/notifications/feed                 (server-sent events for inbox)

# Real-time slot updates
WS     /ws/calendar?scope=doctor:{id}|department:{id}|hospital
```

### 9.3 Conventions
- Idempotency-Key header required for `POST /appointments` and `POST /appointments/{id}/reschedule`. Server stores hash of (key, body) and replays response on retry.
- Pagination via `?cursor=` opaque tokens (not offset-based — calendars are write-heavy).
- All list endpoints accept `?fields=` to project columns and reduce payload.
- Error responses follow RFC 7807 (Problem Details for HTTP APIs).
- All write endpoints return the canonical resource representation (no separate fetch needed).

### 9.4 Internal events on the bus

```
appointment.created
appointment.rescheduled
appointment.cancelled
appointment.checked_in
appointment.completed
appointment.no_show
slot.locked
slot.lock_released
schedule.updated
schedule.override_added
notification.requested
notification.sent
notification.failed
notification.delivered
waitlist.slot_offered
waitlist.slot_claimed
```

---

## 10. User Flows

### 10.1 Patient: new booking via WhatsApp (happy path)

```
[User]      "Hi"
[Bot]       "Welcome to <Hospital>. Reply with a number:
             1) Book appointment
             2) My appointments
             3) Cancel/Reschedule
             4) Contact front desk"
[User]      1
[Bot]       Verify identity:
             - if known number → "Booking for: 1) Self  2) Father (Ramesh)  3) Add new"
             - if new → "Send your name to register"  → OTP step
[User]      1
[Bot]       "Choose department:
             1) General Medicine
             2) Cardiology
             3) Pediatrics
             ..."
[User]      2
[Bot]       "Choose a doctor:
             1) Dr. Mehta — ₹600
             2) Dr. Khan  — ₹800"
[User]      1
[Bot]       "Available dates (next 7):
             1) Mon 11 May
             2) Tue 12 May
             3) Wed 13 May
             ..."
[User]      2
[Bot]       "Available times on Tue 12 May:
             1) 10:00 AM
             2) 10:15 AM
             3) 11:30 AM"
            → Soft-lock placed on selected slot for 90s
[User]      2
[Bot]       "Confirm booking?
             Dr. Mehta · Tue 12 May, 10:15 AM · ₹600
             1) Confirm  2) Cancel"
[User]      1
[Bot]       "Booked! Reference: HMS-3F2A.
             We'll remind you 24h and 2h before. Reply C to cancel anytime."
            → Confirmation event, audit row, notification queued
```

### 10.2 Patient: reschedule

```
[Bot menu]  → "My appointments" → list upcoming
[User]      picks one
[Bot]       "1) Reschedule  2) Cancel  3) Back"
[User]      1
[Bot]       presents same slot picker (same doctor)
            soft-locks new slot, releases old slot
[Bot]       confirms; old slot returns to availability;
            waitlist for old slot is notified
```

### 10.3 Staff: emergency leave

```
Staff opens doctor's calendar
→ "Mark unavailable from 15:00 today onwards"
→ System fetches all booked appointments in that window
→ For each: status → cancelled (system-initiated); enqueue reschedule-offer notifications
→ Patients receive WhatsApp message: "Sorry, Dr. Mehta is unavailable today.
   Tap below to rebook, or call us for help."
→ Staff dashboard shows count of cancellations and notification delivery status
```

### 10.4 Staff: manual booking

```
Staff opens "New appointment"
→ Searches patient by name/phone (or creates new)
→ Picks doctor → date → slot
→ The same slot-locking + DB unique-index path as online
→ If conflict (race with online user): UI shows
  "Slot just taken. Please pick another."
→ Booking saved; patient receives WhatsApp/SMS confirmation.
```

### 10.5 Patient: contact front desk

This flow is reachable from the main menu, from the reserved keyword `help` / `agent` / `staff` at any point, or auto-offered after 3 invalid inputs.

```
[User]      "agent"   (or selects "Contact front desk" from menu)
[Bot]       Detects current front-desk status from hospital config:

            CASE A — within calling hours
            "Front desk is open until 8:00 PM today.
             How would you like to connect?
             1) Call now (tap-to-call: +91 ...)
             2) Chat with a staff member here on WhatsApp
             3) Request a callback
             4) Back to menu"

            CASE B — outside calling hours
            "Front desk is closed (opens tomorrow at 9:00 AM).
             1) Request a callback
             2) Leave a message for the front desk
             3) Back to menu"

            CASE C — emergency keyword detected
            "If this is a medical emergency, please call:
              • Hospital ER: +91 ...
              • National emergency: 112
             Do not wait for a chat reply."
            (this bypasses the menu — see FR-P8.9)

[User]      2  (chat with staff)
[Bot]       "Connecting you to the front desk. Typical wait: under 5 min."
            → Handoff request created: status=requested
            → Bot stops auto-replying
            → Context payload (last 10 turns + booking draft + profile)
              attached to the request
            → Front-desk console (FR-A13) lights up; SLA timer starts

[Staff]     Picks up the request → status=assigned → active
[Staff]     Replies in chat (patient sees a normal WhatsApp message
            from the same hospital number; no UX seam)
[Staff]     Resolves issue (e.g., books the slot directly via inline
            quick-action), tags resolution, hands back to bot
[Bot]       "You're back with the assistant. Reply 'menu' anytime."
            → Handoff status=resolved; audit row written
```

Callback path (CASE A.3 / CASE B.1):

```
[Bot]       "When should we call you back?
             1) Within the next 2 hours
             2) Later today
             3) Tomorrow morning
             4) Pick a specific time"
[User]      2
[Bot]       "What's it about? (helps us prepare)
             1) Booking help
             2) Reschedule/cancel
             3) Doctor question
             4) Other"
[User]      1
[Bot]       "Got it. Front desk will call +91 9X... later today.
             You'll get a WhatsApp confirmation when it's scheduled."
            → Callback ticket created in front-desk inbox with SLA
```

---

## 11. Edge Cases

| # | Scenario | Expected behavior |
|---|---|---|
| E1 | Two users confirm the same slot within milliseconds | Redis lock + DB unique index ensure exactly one wins. Loser sees "slot just taken" and is shown fresh availability. |
| E2 | Doctor becomes unavailable mid-day | Staff triggers emergency leave; system cancels future bookings, notifies patients, offers reschedule with one tap. |
| E3 | WhatsApp delivery failure | Adapter marks notification failed → falls back to SMS → falls back to Email. Each attempt logged. Terminal failure surfaces as a staff-actionable alert in the inbox. |
| E4 | User abandons mid-booking | Soft-lock auto-expires after 90s. Chat session expires after 10 min. On next message, bot greets with main menu (no zombie state). |
| E5 | Network failure during booking commit | Idempotency-Key replays; if the original transaction succeeded, the retry returns the existing appointment. If it didn't, retry creates it. No double-bookings, no lost requests. |
| E6 | Offline (front-desk) booking races with online | Same code path → same constraints → first writer wins. The second commit hits the DB unique-index violation and is reported back as "slot taken." |
| E7 | Appointment overlap (e.g., 15-min slots, doctor changes to 30 min) | Schedule change runs a validation pass: existing bookings outside the new schedule are flagged on a reconciliation screen for staff to resolve manually. The system never silently moves a confirmed appointment. |
| E8 | Time slot expires while user is selecting | Soft-lock TTL fires; on confirm, lock check fails → bot says "this slot expired" and re-shows availability. |
| E9 | Invalid patient data (e.g., DOB in future, name = digits only) | Per-field validation rules; bot re-prompts in user's language; after 3 failures, offers handoff. |
| E10 | Repeat / spam bookings (same patient, same doctor, same day) | Throttle: max N active bookings per (patient, doctor, date) — default 1. Configurable per hospital. |
| E11 | Emergency hospital closure (entire site) | Hospital admin toggles "closed for date range" → all bookings in window cancelled with bulk notification + audit entry per appointment. |
| E12 | Partial system outage (notifications module down) | Bookings still commit (notifications go to outbox). When notification service recovers, outbox relay drains backlog. Monitoring alerts on outbox lag > threshold. |
| E13 | OTP brute force | Rate-limit per phone (max 5/hour) and per IP. Lockout with exponential backoff on repeated failure. |
| E14 | WhatsApp number changes (patient gets new SIM) | Profile recovery flow: verify identity via DOB + name + last visited doctor; staff-mediated handoff for ambiguous cases. |
| E15 | Two patient profiles on same number share appointments | Active booking prompt always asks "for whom?" — appointment is bound to the chosen profile, not the WhatsApp identity. |
| E16 | Daylight Saving Time transition (relevant to global expansion) | All slots stored in UTC; rendered in hospital-local timezone. Slots that fall in the gap are skipped; ambiguous slots disambiguated with explicit "early/late" labels. |
| E17 | Holiday declared after bookings exist | Affected appointments auto-cancelled with notification; staff sees a confirmation step before the holiday is finalized to avoid accidental mass-cancel. |
| E18 | Same doctor, parallel slots (e.g., shared OPD room) | `max_parallel_patients` per slot supported in schedule config. Unique index becomes `(doctor_id, slot_start_at, sequence)` where sequence is allocated via a counter. |
| E19 | Patient asks for front desk outside calling hours | Bot suppresses the phone number, offers callback / leave-a-message instead, and quotes the next opening time in the patient's timezone. |
| E20 | All front-desk agents are busy when handoff requested | Patient is queued with a position estimate ("you're #3, ~12 min wait"). If wait exceeds threshold, bot auto-offers callback as alternative. SLA breach raises a supervisor alert. |
| E21 | Patient sends emergency-keyword message mid-booking | FSM state is preserved but the emergency notice (FR-P8.9) takes over immediately. Booking draft is held; user can resume after acknowledging. Logged separately for safety review. |
| E22 | Staff handed conversation back to bot, but patient keeps replying to staff agent | Bot recognizes that the next message is conversational and tries normal intent matching; if it can't, it auto-re-handoffs to the same agent (sticky routing for 30 min). |
| E23 | Front-desk WhatsApp number is rate-limited / templates rejected | Live handoff falls back to SMS-with-callback-link; staff console shows the channel-degraded banner. |
| E24 | Patient abandons during active handoff | Handoff auto-resolves as `abandoned` after 30 min idle on the patient side; agent gets a notification and is freed for the next request. |
| E25 | Multiple handoff requests from the same patient in short window | Deduped to a single open request; new messages append to the existing thread rather than creating a parallel ticket. |

---

## 12. Security & Compliance

### 12.1 AuthN / AuthZ
- **Patients** authenticate via WhatsApp number ownership (OTP at first contact; trusted thereafter for the lifetime of the WhatsApp identity, with periodic re-verification on sensitive actions).
- **Staff** authenticate via email + password + optional TOTP MFA. Passwords hashed with Argon2id.
- **JWT** with short-lived access tokens (15 min) and refresh tokens (7 days, rotated on use, revocable).
- **RBAC** enforced at the API layer using policy decorators; row-level security at the DB layer for hospital scoping.

### 12.2 Data protection
- TLS 1.2+ everywhere. HSTS on browser-facing domains.
- AES-256 at rest (managed encryption on Postgres + object store).
- Sensitive PII (phone, DOB) column-encrypted with envelope encryption (KMS-managed keys, rotated quarterly).
- All OTPs and password hashes are never logged.

### 12.3 Compliance posture
- **DPDP Act (India):** explicit consent at first WhatsApp interaction, data-purpose disclosure, data-deletion request flow, breach-notification process.
- **HIPAA-aligned (forecast):** BAAs with subprocessors before US launch; access logging on every PII read.
- **PCI:** out of scope for v1 (no payment processing).

### 12.4 Operational security
- Quarterly external penetration test before GA, then annually.
- Continuous SAST + SCA in CI; container image scanning before deploy.
- Secrets in a managed vault (AWS KMS/Secrets Manager / GCP Secret Manager). Never in env files in repos.
- Least-privilege IAM; production access via approved bastion only; all admin actions logged.
- Background checks for any engineer with prod access.

### 12.5 Audit & traceability
- Every state-changing API request emits an audit row (actor, action, resource, IP, user-agent, before/after).
- Audit log is append-only; integrity-hashed daily (chained hash) so tampering is detectable.

---

## 13. Scalability Considerations

### 13.1 Read scaling
- Postgres read replicas for the calendar/list endpoints (eventually-consistent reads acceptable since the source-of-truth check happens at write time).
- Slot-availability cache in Redis (TTL 30s, invalidated on write).
- BFF responses cacheable at CDN where they don't include patient PII (departments list, hospital info).

### 13.2 Write scaling
- The hot path is `POST /appointments`. Profile shows the tightest contention is the Redis lock + DB unique index. Both scale horizontally with sharding by `hospital_id` once we cross ~100 hospitals.
- Slot-locking sharding: `slot:{hospital_id}:{doctor_id}:{slot_start_iso}` keys naturally distribute across Redis cluster slots.

### 13.3 Multi-tenant scaling
- v1: single shared cluster, row-level isolation by `hospital_id`.
- v2 (premium tier): schema-per-hospital for hospitals with stricter isolation needs.
- v3: regional shards by hospital country/region to keep data residency compliant.

### 13.4 Asynchronous workloads
- Notifications, reminders, waitlist offers, audit fan-out all consume from the event bus; can scale workers independently of synchronous traffic.
- Reminder dispatch uses a scheduled-job table (`reminders` indexed by `due_at`) polled by a single elected leader to avoid duplicate sends.

### 13.5 Capacity targets
| Metric | v1 target | v2 target |
|---|---|---|
| Hospitals on one deployment | 1 | 100 |
| Bookings / day / hospital | 5,000 | 10,000 |
| Concurrent chat sessions | 200 | 5,000 |
| WhatsApp messages / minute (in/out) | 500 | 10,000 |

---

## 14. Future Enhancements

| # | Capability | Notes |
|---|---|---|
| F1 | Multi-hospital SaaS onboarding | White-label admin dashboard, per-tenant branding, billing. |
| F2 | AI voice bot integration | IVR/voice channel reusing the same Conversation FSM. |
| F3 | Doctor analytics | Utilization, no-show rate, patient demographics, revenue per slot. |
| F4 | Prescription integration | Connect to ePharmacy / national drug catalogs; e-Rx generation. |
| F5 | Payment gateway | Pre-paid bookings with refund flows on cancellation. |
| F6 | EMR/EHR integration | HL7 FHIR adapters for clinical record exchange. |
| F7 | Lab/diagnostic booking | Same scheduling engine extended to non-doctor resources (rooms, machines). |
| F8 | Insurance/TPA workflows | Pre-auth, claim filing. |
| F9 | Mobile app (patient) | Optional channel for markets where WhatsApp isn't dominant. |
| F10 | Smart triage / symptom checker | LLM-driven pre-consult to route to the right department. |
| F11 | Family group accounts | First-class household model superseding the v1 multi-profile workaround. |

---

## 15. Suggested Tech Stack

| Layer | Choice | Why |
|---|---|---|
| Backend language | **TypeScript on Node.js** (NestJS) or **Python (FastAPI)** | Both have strong WhatsApp SDK ecosystems and async I/O. Pick based on team strength. |
| Frontend (admin) | **React + TypeScript**, Vite, TanStack Query, Zustand, Tailwind | Mature ecosystem; component reusability for future patient app. |
| Database | **PostgreSQL 15+** with `pgcrypto`, `pg_partman`, `pg_stat_statements` | Strong constraints, partial indexes, JSONB for flexible config. |
| Cache & locks | **Redis** (managed: AWS ElastiCache / GCP Memorystore) | Slot locks, session cache, rate limiting. |
| Event bus | **Kafka** (managed: MSK / Confluent Cloud) — or RabbitMQ for v1 | Durable, replayable, partitioned by hospital. |
| Search/reporting | **OpenSearch / ElasticSearch** (later) | Full-text search on patients, appointments. |
| Object storage | **S3 / GCS** | Audit exports, backups, attachments. |
| WhatsApp | **WhatsApp Business Cloud API (Meta)** | Official, scalable, supports interactive messages. |
| SMS | **Twilio** (primary), local provider fallback per region | Reliable global reach. |
| Email | **AWS SES** or **SendGrid** | Cheap, deliverable. |
| Auth | In-house JWT + Argon2id; **WorkOS / Auth0** for SSO if enterprise-tier later | |
| Infra | **Kubernetes** on AWS EKS / GCP GKE | Standard, portable. |
| IaC | **Terraform** | Declarative infra. |
| CI/CD | **GitHub Actions** + ArgoCD | GitOps deployments. |
| Observability | **OpenTelemetry** → **Grafana / Tempo / Loki / Prometheus** | Open standard, vendor-flexible. |
| Error tracking | **Sentry** | |
| Feature flags | **Unleash** (open source) or **LaunchDarkly** | |
| Testing | Jest/Vitest + Playwright (E2E) + k6 (load) | |

---

## 16. Milestones / MVP Breakdown

### 16.1 MVP (v1) — 12 weeks

**Phase 0 — Foundations (week 1–2)**
- Repo, CI/CD, infra skeleton (cluster, DB, Redis, queue).
- Auth scaffolding, RBAC primitives, audit table.
- Domain model migrations: hospitals, departments, doctors, patients, schedules.

**Phase 1 — Admin core (week 3–5)**
- Admin login, doctor & schedule management UI.
- Slot generation engine + caching.
- Manual booking flow, calendar views.

**Phase 2 — WhatsApp patient channel (week 6–8)**
- Webhook ingress, conversation FSM, OTP flow.
- Department/doctor/slot pickers, soft-lock, booking commit.
- Reschedule / cancel flows.
- Confirmation messages.

**Phase 3 — Notifications & reminders (week 9–10)**
- Outbox + dispatcher.
- WhatsApp / SMS / email adapters with fallback.
- Reminder scheduler.
- Failure alerting.

**Phase 4 — Hardening (week 11–12)**
- Concurrency load tests (1000-thread same-slot test, must produce exactly 1 success).
- Pen test, fixes.
- Pilot deployment with one partner hospital, monitoring tuned.

### 16.2 Post-MVP (v1.1, v1.2)

- Waitlist (v1.1)
- Audit log viewer + exports (v1.1)
- Multi-tenant onboarding (v1.2)
- Doctor self-service availability portal (v1.2)
- Public KPI dashboard (v1.2)

---

## 17. Risks & Mitigations

| Risk | Impact | Likelihood | Mitigation |
|---|---|---|---|
| WhatsApp template approval latency / policy changes | Channel unavailable | Medium | Maintain SMS fallback for all critical messages. Submit templates early; keep alternates. |
| Concurrency bugs cause double-booking | Patient trust collapse, ops cost | Low (with design) but high impact | Belt-and-suspenders (Redis + DB unique index). Mandatory load test before each release on the booking path. |
| Patient PII breach | Regulatory + reputational | Low | Encryption at rest + in transit, column encryption for sensitive fields, regular pentests, least-privilege IAM. |
| Hospital staff resistance to new tooling | Adoption stalls | Medium | UX research with front-desk users; mirror existing mental models; in-person rollout support. |
| Notification cost spike (WhatsApp/SMS) | Margin erosion | Medium | Cost monitoring per hospital; per-tenant budgets; in-app inbox to reduce push volume. |
| Single hospital dependency in MVP pilot | Hard to validate generality | High | Anchor on one hospital but design for multi-tenant from day one. |
| Race condition in offline+online booking | Double-booking | Medium | Single source of truth for slots; offline path uses the same booking API, not a side-channel. |
| Time-zone bugs at expansion | Wrong-time appointments | Medium | Store everything in UTC; render in hospital-local; DST tests in CI. |
| WhatsApp number reuse / SIM change | Identity confusion | Medium | Profile recovery flow + staff-mediated handoff. |
| Vendor lock-in (WhatsApp) | Strategic fragility | Long-term | Channel adapter abstraction so a parallel channel (e.g. RCS) can plug in. |
| Ambiguous patient identity (caregivers) | Wrong patient gets the appointment | Medium | Mandatory "for whom?" prompt every booking; appointment bound to profile not number. |
| Outbox relay backlog under outage | Notification delivery delay | Medium | Monitor relay lag; auto-scale workers; user-facing in-app inbox unaffected. |

---

## 18. Appointment State Machine

```
        ┌──────────────┐
        │   DRAFT      │   (slot soft-locked, not yet committed)
        └──────┬───────┘
               │ commit
               ▼
        ┌──────────────┐    cancel (patient/staff)     ┌──────────────┐
        │   BOOKED     │ ────────────────────────────▶ │  CANCELLED   │
        └──────┬───────┘                                └──────────────┘
               │ reschedule (creates new BOOKED, marks this CANCELLED with reason=rescheduled)
               │ check-in
               ▼
        ┌──────────────┐    no-show timeout            ┌──────────────┐
        │  CHECKED_IN  │ ────────────────────────────▶ │   NO_SHOW    │
        └──────┬───────┘                                └──────────────┘
               │ complete
               ▼
        ┌──────────────┐
        │  COMPLETED   │
        └──────────────┘

Transition table:
  DRAFT      → BOOKED       (commit)
  DRAFT      → EXPIRED      (soft-lock TTL fires)
  BOOKED     → CANCELLED    (patient/staff/system)
  BOOKED     → CHECKED_IN   (front-desk action at hospital)
  BOOKED     → NO_SHOW      (post-slot grace period elapsed; auto-job)
  CHECKED_IN → COMPLETED    (consultation finished)
  CHECKED_IN → CANCELLED    (rare; e.g. doctor calls off after check-in)

Each transition writes appointment_events with actor, reason, before/after.
Illegal transitions are 409 Conflict at the API.
```

---

## 19. Example Appointment Lifecycle

```
T-3d   Patient sends "Hi" on WhatsApp
       → returning user, main menu shown
T-3d   Books Dr. Mehta, Tue 10:15 AM
       → status: DRAFT → BOOKED (atomic)
       → outbox: appointment.created
       → notification queued: confirmation
       → reminder jobs scheduled for T-24h, T-2h
T-1d   24h reminder fires
       → WhatsApp template message sent
       → notification.delivered (read receipt later)
T-2h   2h reminder fires
       → "Reply 1 to confirm, 2 to cancel"
       → patient replies 1 → no state change, but flag set
T-0    Patient arrives, front-desk checks in
       → status BOOKED → CHECKED_IN
T+30m  Consultation ends, staff marks complete
       → status CHECKED_IN → COMPLETED
       → optional post-visit feedback message
```

---

## 20. Suggested KPIs / Metrics

### 20.1 Product
- Booking completion rate (started → confirmed)
- Median time-to-book in WhatsApp
- Channel mix (% online vs. offline)
- No-show rate (and delta after reminders launched)
- Reschedule rate
- Patient NPS / CSAT (post-visit one-tap survey)

### 20.2 Operations
- Front-desk staff hours saved (proxy: % bookings created via patient channel)
- Doctor utilization (% of available slots booked)
- Waitlist conversion rate (offered → claimed)
- Cancellation lead time distribution
- **Automation deflection rate** — % of patient sessions that completed without a front-desk handoff. Drop here is an early warning that the bot has a new failure mode.
- **Handoff response time (p50/p95)** vs. configured SLA, by hour-of-day.
- **Callback fulfillment rate** — % of requested callbacks completed within the promised window.
- **Top handoff resolution codes** — which buckets the bot is failing on most (drives bot improvement backlog).

### 20.3 Reliability
- Booking API p50/p95/p99 latency
- Booking error rate
- Notification delivery rate per channel
- Outbox relay lag
- WhatsApp template approval/error rate

### 20.4 Security
- Failed login rate
- OTP abuse signal rate
- Time-to-detect for audit-flagged anomalies

---

## 21. Logging, Monitoring, Backup

### 21.1 Logging
- Structured JSON logs with correlation IDs propagated through the conversation, BFF, and async workers.
- PII redaction at the log forwarder (no phones, OTPs, names in logs above DEBUG; DEBUG never enabled in prod).
- Retention: 30 days hot, 1 year cold.

### 21.2 Monitoring & alerting
- RED metrics on every HTTP endpoint and queue consumer.
- Synthetic checks: full booking flow runs every 5 minutes from outside the cluster.
- Alert on: booking error rate > 1% / 5min, notification dispatcher lag > 5 min, OTP abuse signal, audit log integrity check failure.
- Dashboards per hospital so operators can self-serve.

### 21.3 Backup & disaster recovery
- Postgres: continuous WAL archiving + nightly base backups, 30-day point-in-time recovery.
- Cross-region replica for production DB; failover runbook tested quarterly.
- Object storage versioning + lifecycle to Glacier after 90 days.
- Annual DR drill: full restore into a clean account; measure RPO/RTO; publish results.

---

## 22. Microservice Decomposition (future, post v1)

If/when extraction is warranted, the natural service boundaries are:

1. **Identity Service** — patients, staff, OTP, sessions, RBAC.
2. **Catalog Service** — hospitals, departments, doctors.
3. **Scheduling Service** — schedules, slots, blocks, leaves.
4. **Booking Service** — appointment lifecycle, slot locking, audit.
5. **Conversation Service** — WhatsApp FSM, intent routing, localization.
6. **Notification Service** — channel adapters, retries, reminders.
7. **Reporting Service** — KPIs, exports.
8. **Waitlist Service** — queue management, offers.

Inter-service contracts use the same event names already published on the bus during the modular monolith phase, which keeps the migration mechanical rather than design-heavy.

---

## 23. Open Questions

| # | Question | Owner | Decision needed by |
|---|---|---|---|
| OQ1 | Backend language: Node/TS vs Python/FastAPI | Eng Lead | End of week 1 |
| OQ2 | Event bus: Kafka vs RabbitMQ for v1 | Eng Lead | End of week 1 |
| OQ3 | Pilot hospital selection | PM + BD | Week 2 |
| OQ4 | Languages for v1 launch | PM + Hospital | Week 2 |
| OQ5 | Reminder timing defaults | PM + Clinical | Week 3 |
| OQ6 | No-cancel window policy | PM + Clinical | Week 3 |
| OQ7 | Whether to gate booking on consent ack at first message | Legal | Week 3 |
| OQ8 | Whether multi-profile under one number is v1 or v1.1 | PM | Week 4 |

---

## 24. Glossary

| Term | Meaning |
|---|---|
| **Slot** | A bookable unit of doctor time, derived from `doctor_schedules` minus overrides and existing bookings. |
| **Soft-lock** | A short-lived Redis-held reservation that prevents another user from booking the same slot while a user is mid-flow. |
| **Outbox** | A DB table written in the same transaction as a domain change, drained asynchronously to publish events reliably. |
| **FSM** | Finite State Machine — used both for the conversation flow and the appointment lifecycle. |
| **BFF** | Backend-for-Frontend — the API layer tailored to the admin UI. |
| **DLQ** | Dead-Letter Queue — terminal destination for messages that cannot be processed after retries. |
| **WABA** | WhatsApp Business Account — the Meta-side account used for the Cloud API. |

---

*End of document.*
