# MedLife

## 1. What to install first

For the quickest setup on Windows, install **Python 3.12** and **Docker Desktop**. This guide uses PowerShell.

| Software | When you need it | Purpose |
| --- | --- | --- |
| [Python 3.12](https://www.python.org/downloads/windows/) | Required | Runs the project launcher |
| [Docker Desktop](https://www.docker.com/products/docker-desktop/) with Compose v2 | Required for the quick start | Runs the web server, Django API and PostgreSQL |
| [Git](https://git-scm.com/downloads) | Only if cloning the repository | Downloads the source and tracks changes |
| [VS Code](https://code.visualstudio.com/download) | Optional | Opens the project and its integrated terminal |

Docker installs the application dependencies inside containers, including Node.js, Django and PostgreSQL. You can run the demo without a Gmail account or a Supabase project. For a setup without Docker, see [Local development](#10-local-development).

## 2. Run the project

### Step 1 — Verify the installation

Start Docker Desktop and wait for the engine to start. Open PowerShell and run each command.

```powershell
python --version
docker compose version
docker info
```

The first two commands should show version numbers. The last should include a **Server** section. If Windows recognizes `py` instead of `python`, use `py --version` and `py start.py`.

### Step 2 — Open the correct folder

1. On GitHub, select **Code → Download ZIP** and extract the archive. If you already cloned the repository, open your local copy.
2. In VS Code, choose **File → Open Folder**. Select the folder that contains [start.py](start.py), [compose.yaml](compose.yaml), `frontend/` and `backend/` together.
3. Choose **Terminal → New Terminal**. Verify the current folder with the following commands.

```powershell
Get-Location
Test-Path .\start.py
Test-Path .\compose.yaml
```

Both checks should return `True`. If either returns `False`, run the following command from the extracted project folder to locate the launcher.

```powershell
Get-ChildItem -Path . -Filter start.py -File -Recurse | Select-Object -ExpandProperty FullName
```

Open the folder containing that file in VS Code. The folder name depends on where you extracted or cloned the project.

### Step 3 — Start MedLife

From the folder containing `start.py`, run one command.

```powershell
python start.py
```

On the first run, the launcher generates local credentials in `.env.medlife`. Docker builds the frontend and backend, starts PostgreSQL, applies Django migrations and loads fictional records with seven days of doctor schedules. The terminal prints the local address and demo password when the services are ready.

### Step 4 — Sign in and verify the setup

| Open | Email | Password |
| --- | --- | --- |
| [Patient portal](http://localhost:5173/#/Sign-in) | `patient@medlife.test` | Printed by the launcher |
| [Doctor portal](http://localhost:5173/#/Sign-in) in a second browser profile | `doctor@medlife.test` | Same demo password |

On a fresh database, open **Queue** in both profiles. Call Nila from the doctor portal. Her patient view should update within about five seconds. This checks the frontend, API and database together.

**** Implement a secure Admin Login system for the MedLife Healthcare Management CMS.

Login URL: /medlife_admin/

Initial Super Admin Credentials:

Email: sojoladmin@gmail.com

Password: sojol@3997

### Step 5 — Stop or restart

Run this from the same folder to stop the services while preserving the database volume.

```powershell
docker compose --env-file .env.medlife --profile gmail down
```

Run `python start.py` to restart. Keep the same Compose project name and `.env.medlife` file. The seed command sets passwords only when creating accounts.

## 3. Project brief

MedLife is a full-stack web application for a healthcare and diagnostic center with branches in **Dhaka, Faridpur and Rajbari**. It brings appointments, patient queues, diagnostic reports and consultation payments into one system.

The project addresses three everyday problems. Patients need to know when a doctor is available, receptionists need to prevent conflicting bookings, and laboratory teams need to control when a result becomes visible. MedLife connects these tasks through a shared patient record and role-specific workspaces.

> This is a local development demo with fictional data, shared demo credentials and Django debug mode enabled. Use fictional records only.

## 4. Features and implementation

| Business need | What the user can do | How it works |
| --- | --- | --- |
| Find care across branches | Browse departments, compare fees and choose a time | React filters the doctor directory using branch and slot data from Django. |
| Avoid booking conflicts | Book, cancel or move an eligible visit | Django locks records during booking. PostgreSQL enforces slot uniqueness and prevents overlapping doctor sessions. |
| Follow a queue | See the current serial, patients ahead and estimated wait | Reception checks patients in. Doctor actions change the queue, which the portal refreshes every five seconds. |
| Protect diagnostic results | Track collection, review and publication | A technician submits findings. A separate reviewer can return or publish the report. Django hides unpublished results from patients. |
| Track payments | Record a discount, partial payment or refund and print a statement | The server calculates the consultation balance from ledger entries and checks refund limits. |
| Communicate changes | Read notices, receive optional booking emails and contact a branch | Django stores notices and enquiries. A separate worker retries failed confirmation emails. |
| Monitor operations | Filter branch activity, review schedules and inspect changes | Managers see branch-scoped records. Audit entries capture the actor, action, target and time. |

## 5. How a visit moves through MedLife

```mermaid
flowchart TD
    A["Patient chooses doctor and time"] --> B{"Slot available at confirmation?"}
    B -->|No| C["Choose another time"]
    C --> A
    B -->|Yes| D["Save appointment and notification"]
    D --> E["Reception checks patient in"]
    E --> F["Doctor calls patient and starts consultation"]
    F --> G{"Diagnostic test ordered?"}
    G -->|No| H["Complete consultation"]
    G -->|Yes| I["Lab collects sample and submits findings"]
    I --> J{"Reviewer approves?"}
    J -->|Return| L["Technician revises findings"]
    L --> J
    J -->|Publish| K["Patient can open the report"]
```

The diagram follows the report when a test is ordered. The doctor can complete the consultation while the laboratory continues processing the test.

## 6. Demo accounts and walkthrough

On a fresh database, Nila Karim is already waiting at the Dhaka branch. Follow her visit with the accounts below. Each uses the password printed by the launcher.

| Sign in as | What to try |
| --- | --- |
| `patient@medlife.test` | Open **Queue** to see your serial. Check **Reports** for the pending blood test. |
| `doctor@medlife.test` | Call Nila, start the consultation, order a test and complete the visit. Watch the patient view update. |
| `lab@medlife.test` | Collect the sample and submit fictional findings for review. |
| `reviewer@medlife.test` | Return the report for correction or publish it. Reopen the patient portal to download the published result. |
| `reception@medlife.test` | Search for `01000000011`, book a Dhaka visit and check the patient in on the appointment date. |
| `finance@medlife.test` | Record a discount, partial payment or refund and inspect the consultation statement. |
| `manager@medlife.test` | Schedule a doctor, review branch activity and answer a patient enquiry under **Support**. |
| `arif@medlife.test`, `nadia@medlife.test` | Compare schedules and queues for two other doctors. |

To try a new patient journey, [register](http://localhost:5173/#/Register), [find a doctor](http://localhost:5173/#/Doctors) and select a branch, date and available time. The directory supports Dhaka, Faridpur and Rajbari. All appointment times use `Asia/Dhaka`. Consultation amounts are recorded in whole Bangladeshi taka (BDT).

## 7. System architecture

| Component | Technology | Responsibility |
| --- | --- | --- |
| Web interface | React, TypeScript, Vite, Tailwind CSS, Lucide | Responsive public directory, full-width navigation and role-specific workspaces |
| REST API | Django 5.2, Django REST Framework | Session authentication, CSRF protection, authorization, validation and workflow rules |
| Database | PostgreSQL 17 in Docker, Django ORM, psycopg | Persistent records, relational constraints, transactions and locking |
| Local runtime | Docker Compose, Nginx | Serve the frontend and proxy API and admin requests on port 5173 |
| Optional email worker | Django management command, Gmail SMTP | Deliver booking confirmations from a persistent queue |

The browser sends requests to Django through relative `/api/` URLs. Database credentials stay on the server. The same Django project handles interactive requests and background commands.

### What happens when two people book the same slot?

1. Django checks the caller's role and locks the relevant session and patient records inside a transaction.
2. PostgreSQL enforces one non-cancelled booking per slot. A conflicting request receives **HTTP 409**.
3. A successful request saves the visit, audit entry and in-app notice together. When confirmation email is enabled, it also saves a pending email job.
4. The worker delivers the email separately. A temporary SMTP failure leaves the appointment intact.

| Other failure case | How MedLife handles it |
| --- | --- |
| Double-click or network retry | Reusing the same idempotency key and payload returns the previous success. Reusing the key for a different payload causes a conflict. |
| Rescheduling fails | Cancellation and replacement share a transaction, so the original visit survives a failed move. |
| Doctor scheduled at two branches at once | A PostgreSQL exclusion constraint rejects overlapping active sessions for the same doctor. |
| Two staff members edit a visit | A version check rejects stale changes. Queue serials are unique within a session. |
| A report is still being reviewed | Patients can track progress, but the API withholds the result until publication. |
| A refund exceeds payments received | The server checks the balance before recording the refund. |

The portal refreshes every five seconds. Queue order follows scheduled time among checked-in patients. Waiting times are estimates based on 15-minute consultations. Support requests refresh every ten seconds.

## 8. Project structure

| Path | Contents |
| --- | --- |
| [frontend/src](frontend/src/) | Public pages, navigation, patient and staff views, API client and styling |
| [backend/clinic/models.py](backend/clinic/models.py) | Data model and database constraints |
| [backend/clinic/services.py](backend/clinic/services.py) | Booking, queue, reporting and financial rules |
| [backend/clinic/api.py](backend/clinic/api.py) | Directory, authentication, patient lookup and workflow endpoints |
| [backend/clinic/account.py](backend/clinic/account.py) | Profile, password reset and branch support |
| [backend/clinic/migrations](backend/clinic/migrations/) | Versioned PostgreSQL schema changes |
| [backend/clinic/management/commands](backend/clinic/management/commands/) | Demo data, reminders and email delivery |
| [docs/requirement.txt](docs/requirement.txt) | Original requirements draft and proposed scope |

## 9. REST API

The [URL configuration](backend/config/urls.py) lists the registered routes. The frontend uses Django session cookies and sends the CSRF token from `GET /api/home/` with writes.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/home/` | Branches, doctors, future slots, session identity and CSRF token |
| POST | `/api/auth/` | Register, sign in or sign out |
| GET | `/api/desk/` | Fetch the caller's permitted workspace records |
| POST | `/api/change/` | Perform a workflow action with a UUID in the `Idempotency-Key` header |
| GET | `/api/patients/` | Reception lookup by exact phone number |
| GET, POST | `/api/profile/` | Read account details or update a patient contact number |
| GET, POST | `/api/support/` | Read enquiries, submit a question or reply as the assigned branch manager |
| POST | `/api/reset/` | Request a reset link or set a password using a valid token |

## 10. Local development

Use these steps if you want to run the frontend and backend directly on your computer. Skip this section if the Docker quick start worked for you.

For development without Docker, use Python 3.12, Node.js 24 and a fresh PostgreSQL database named `medlife`. The migration role needs permission to install `btree_gist`. The test role needs permission to create an isolated test database.

### Backend

From the root, run the following in PowerShell.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

For macOS or Linux, activate the environment with `source .venv/bin/activate` and use `cp .env.example .env`. Skip the copy step if you already have a configured file.

Edit `backend/.env` using the [environment template](backend/.env.example). Set `DJANGO_SECRET_KEY` to the generated value, fill in the database connection fields and add `DEMO_PASSWORD` with at least ten characters. Keep credentials out of Git.

```bash
python manage.py migrate
python manage.py demo
python manage.py runserver
```

### Frontend

In a second terminal, start from the project root.

```bash
cd frontend
npm ci
npm run dev
```

Open [localhost:5173](http://localhost:5173). Vite proxies API requests to Django on port 8000.

### Administration and database hosting

Create a separate administrator with `python manage.py createsuperuser` from the backend directory, or run `docker compose --env-file .env.medlife exec api python manage.py createsuperuser` from the root. Open [Django Admin](http://localhost:5173/admin/). Configure staff roles and branches there. Each doctor needs a linked doctor profile.

Docker uses its own PostgreSQL volume. **Supabase is optional and has not been connected to this demo.** For an existing database, compare a schema-only export with the Django migrations before applying changes. Use a separate development database, configure TLS and limit Data API access to application tables.

## 11. Notifications

- **In-app reminders** — Schedule `python manage.py reminders` every five minutes from the backend. The command creates one reminder per upcoming booking within the next hour. Compose does not schedule it automatically.
- **Password recovery** — Debug mode writes reset emails to `backend/local-mail/`, or `/app/local-mail/` inside the API container. Links expire after 30 minutes.
- **Gmail confirmations** — Disabled by default. The worker sends the appointment date, time and portal instructions. It skips demo addresses ending in `.test`, profiles without accounts and visits cancelled before processing.

<details>
<summary>Enable Gmail for a local demonstration</summary>

Use a sender account with two-step verification and an [app password](https://myaccount.google.com/apppasswords), if available. After the first Docker launch, append these settings to the root `.env.medlife` file, preserving the generated values.

```dotenv
BOOKING_EMAILS=1
GMAIL_SENDER=your-account@gmail.com
GMAIL_APP_PASSWORD=replace_with_app_password
```

Restart with `python start.py`. Register a fictional patient using an inbox you control and book a future slot. For manual development, put the same variables in `backend/.env`, restart Django and run `python manage.py booking_mail --loop` in another terminal.

The worker makes up to four attempts for ordinary transport errors. A crash after SMTP acceptance can cause a duplicate. Set `BOOKING_EMAILS=0` and restart to disable delivery. Pending jobs can resume when re-enabled.

</details>

## 12. Testing

| Working directory | Command | Coverage |
| --- | --- | --- |
| `backend/` | `python manage.py test clinic` | Concurrent booking, retries, rollback, access restrictions, queue transitions, refunds, support and email delivery |
| `frontend/` | `npm run build` | TypeScript checks and production bundling |
| Project root | `python tests/menu_and_support.py` | Browser navigation, branch enquiries and consultation statements |

The [browser smoke test](tests/menu_and_support.py) writes fictional records. Use a fresh local demo at `http://127.0.0.1:5173`, install Playwright with `python -m pip install playwright` and `python -m playwright install chromium`, then set the shell's `DEMO_PASSWORD` to the generated demo password.

## 13. Roadmap

- [ ] Enforce one appointment per patient, doctor and Bangladesh calendar day across all branches. Show **Booked** in place of same-day slots. The current restriction is per session.
- [ ] Add verified patient account linking and staff review of possible duplicate profiles.
- [ ] Track barcoded specimens and retain immutable versions of corrected reports.
- [ ] Add itemized diagnostic invoices. The current ledger covers consultations and records simulated payments.
- [ ] Paginate directory and workspace results beyond the current limits of 1,500 slots and 250 visits.
- [ ] Verify backup restoration, outbound email controls and deployment settings before hosting publicly.


