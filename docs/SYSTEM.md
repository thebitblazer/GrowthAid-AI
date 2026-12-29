# Demonstration and system guide

## Walkthrough

The isolated seed has 22 fictional children, 105 visits and four independent passwords. Anya Demo has monthly observations and an upcoming visit. Dev Demo has a falling trajectory and overdue review. Sara Demo has no visits. Kiran, Meera, Ravi and Neha illustrate low height, wasting, low weight and overweight. Dates are relative to first initialization.

- **Nurse** — use Register child. Select an existing caregiver only after verifying authority. Alternatively leave the link blank, issue an invitation on the profile and hand the single-use code directly to the verified caregiver. Record optional birth, maternal, dietary, illness, household and environmental history. Use unknown or unavailable responses where appropriate. Research participation is separate.
- For a reproducible fictional example use a girl born 480 days ago. Record lying measurements 120, 90, 60, 30 and zero days ago, respectively 9.0/74, 9.3/75, 9.5/76, 9.6/77 and 9.2/78 in kg/cm. Review each preview. The decline prompts review. Request a correction if needed.
- **Doctor** — search by name or ID. Review WHO results, notes and trends. Acknowledge findings with an action note. Confirm or dismiss requested corrections. Schedule a check three days ahead, assign a nurse and enter instructions suitable for the family. Download the PDF. The assigned nurse can find the plan under My assignments and complete it after review.
- **Caregiver** — use the seeded login or activate a new account while signed out within 24 hours of invitation. Read reminders before closing the plan, inspect measurements, switch chart metrics, and download the family PDF. Manage inbox preferences, withdraw research consent or disconnect access. Contact staff to restore access. The system accepts no home measurements.
- **Administrator** — view hospital analytics and community comparisons. No patient chart access. Account provisioning is a separate local operator task.

Doctors and nurses share the clinic roster, registration, assessment, review notes, staff reports, scheduling and completion. Assignment is a work queue. Only doctors can replace a measurement or adjudicate a correction. Staff verify guardian identity outside the software. Each child has at most one linked caregiver. A caregiver can see multiple authorized children. A changed link clears prior model consent on existing records. Withdrawal hides historical research estimates, retaining the audit history.

## Modules and storage

Flask in app.py serves Jinja templates, local styles and SVG charts through Waitress. portal.py handles activation, consent, correction requests, family PDFs and inbox routes. report.py renders PDFs on demand. growth.py reads reference/ tables. care.py validates extended history and selects educational guidance. support.py separates trajectory monitoring from optional survey_model.py inputs. districts.py serves local aggregates. notifications.py schedules events and push.py handles optional delivery. demo.py initializes only the isolated fictional store.

[Schema v2](../schema.sql) uses foreign keys, one active visit per child per date and one pending correction per visit. A visit stores measured values, calculated results, author, factor snapshot and predecessor reference. Date of birth and reference sex lock after the first visit. A correction preserves earlier records and can reopen subsequent reviews.

~~~mermaid
erDiagram
  users |o--o{ children : guardian
  users ||--o{ visits : records
  children ||--o{ visits : measurements
  visits |o--o{ visits : supersedes
  visits ||--o{ reviews : reviewed
  visits ||--o{ correction_requests : proposed
  children ||--o| invitations : pending
  children ||--o{ followups : plans
  followups ||--o| assignments : allocated
  users ||--o{ assignments : nurse
  users ||--o| preferences : sets
  users ||--o{ subscriptions : registers
  users ||--o{ notifications : receives
  children ||--o{ notifications : concerns
  users |o--o{ audit : actor
~~~

Login attempts are time-limited counters. Audit entries carry action, UTC timestamp and optional actor, child and item IDs. Clinical dates and reminder windows use server-local dates.

## HTTP surface

HTML forms use session cookies and a hidden csrf field on every POST. The shorthand C below means /child/&lt;integer id&gt;. The interface is intended for the bundled browser client.

| Method and route | Access and response |
|---|---|
| GET /healthz, /sw.js, /static/* | Public schema status JSON, worker and public assets |
| GET/POST /login, /activate and POST /logout | Authentication, anonymous invitation redemption, session revocation |
| GET/POST / | Role dashboard and search |
| GET/POST /new, C/edit, C/visit | Staff profile and assessment forms. Visit accepts day, kg, cm, posture, oedema and record version. Doctor correction requires reason |
| GET C | Staff or linked caregiver, filtered chart and history |
| POST C/research | Staff with current consent, local or demo only. Send version and latest visit ID, or day for an unsaved preview. Optional outcome requests one explanation. Returns a no-store HTML fragment. |
| POST C/action | Staff schedule, complete or acknowledge |
| POST C/request, C/dismiss, C/invite | Staff request, doctor dismissal, staff invitation |
| POST C/consent | Linked caregiver withdrawal or unlink |
| GET C/report, C/summary | Staff clinical PDF or linked caregiver family PDF |
| GET /analytics, /community | Staff or admin. Period 30, 90 or all. Community scope district or state, indices a and b |
| GET/POST /inbox, GET /inbox/count, POST /inbox/device | Staff and caregivers. Events and preferences, unread JSON, opt-in device registration |

An expired session redirects to login. Invalid CSRF returns 400, denied actions 403, inaccessible child objects 404, stale writes 409, input errors typically 422 and login throttling 429. Do not prefetch clinical reports. Generating one records an audit event and can notify the family.
