# MedLife
A working development build of a multi-branch clinic system. React, TypeScript, Vite, Tailwind, Django REST Framework and PostgreSQL. All names, addresses, portraits and clinical examples are fictional.

## Windows quick start
Install Python 3.12 and Docker Desktop with Compose v2. Start Docker Desktop. Extract the ZIP and open the MedLife directory in VS Code. In its terminal run

```powershell
python start.py
```

On Windows you can also use py start.py. First launch downloads images and dependencies. Open http://localhost:5173 and use the demo password printed in the terminal. Only local loopback is published. Keep .env.medlife private and preserve it for subsequent launches. The database uses a persistent Docker volume. Run the same command again after editing code. To stop, run

```powershell
docker compose --env-file .env.medlife down
```

## Walkthrough
Open separate browser profiles for patients and staff to keep sessions independent. Each account below ends in @medlife.test and uses the generated demo password.

| Login | Try this |
|---|---|
| patient | Inspect Queue, track the test under Reports, book a new time, move or cancel an unpaid booking. |
| doctor | Open Queue, call Nila, start the consultation, order a fictional test, then complete. |
| reception | Look up 01000000011 in Patients. Book a Dhaka appointment, then check in on its date. |
| lab | Collect the pending test and submit fictional findings. |
| reviewer | Review the submitted text. Return it or publish it. Check the patient portal for the downloadable report. |
| finance | Record a discount, partial payment and refund in whole taka. |
| manager | Add a quarter-hour session, inspect branch activity, close a session and verify the cancellation notice. |
| arif or nadia | See other doctors' schedules. |

Each demo run seeds seven days of sessions. Staff other than doctors work at Dhaka. Doctors see their assigned sessions across branches. Use a new patient account to test public registration. Notifications live in the patient portal. The Compose email worker checks for upcoming reminders every five minutes. Manual installations can use the same worker.

## Development without Docker
Use Python 3.12, Node 24 and a new local PostgreSQL database called medlife. The role running migrations needs permission to install btree_gist. Tests require a local role that can create a test database.

In backend, create a virtual environment and copy .env.example to .env. Fill in local database credentials, set a random DJANGO_SECRET_KEY and add DEMO_PASSWORD with at least ten characters. Use a disposable development database. Run these commands in PowerShell.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py demo
python manage.py runserver
```

In a second terminal from frontend run npm ci and npm run dev. Use port 5173. Run npm run build for the TypeScript and production build checks. From backend run python manage.py test clinic. Use python manage.py createsuperuser for Django administration at /admin/. For staff configure the correct role and branch. For doctors create a Doctor linked to the account. Use the manager portal to schedule visits.

## Design and limits
The draft requirements in docs describe the longer-term project. This version uses a smaller Django schema with clinic_ tables. A session ties a doctor to a branch, fee and time range. Slots are generated every 15 minutes. A visit includes check-in, queue serial and version. PostgreSQL enforces booking uniqueness, doctor overlap exclusion and one active consultation per session. Mutations lock sessions and use request keys. Notices and workflow audit records are written in the same transaction. Rescheduling cancels and rebooks atomically with the same doctor. Queue order uses scheduled time among checked-in patients. Wait times assume 15 minutes per visit. The portal polls every five seconds. The directory returns up to 1500 future slots and the portal lists up to 250 visits.

The demo uses one staff role per account, a simplified collection and review process, text reports and a consultation ledger. Remaining work includes verified patient identity linking and duplicate review, multiple staff roles, recurring schedules, barcoded specimens, versioned corrections, test invoices, background delivery, advanced analytics, access auditing, pagination, secure production hosting and restore testing. No SMS or money is sent.

## Supabase identity and directory connection

Appointments, patients, queues, reports, billing, Django accounts, sessions and audit records remain in **local PostgreSQL**. Supabase Auth verifies regular identities at sign-in. The manager directory CMS uses Django as a server-side proxy to Supabase PostgREST for `branches`, `departments`, `doctors`, `doctor_branches` and `staff_directory`. These systems do not share a database transaction. Do not run Django migrations or `demo` against the hosted Supabase database. The old direct-database Compose profile has been removed; an existing private `.env.supabase` file is not used by this project.

For Docker, set these entries directly in the **project-root** `.env.medlife`; for manual Django development use `backend/.env`. Never put the secret or service role key in a frontend file, Vite variable, command output or Git:

```dotenv
SUPABASE_URL=https://nhqinioeuhgpnfikalir.supabase.co
SUPABASE_PUBLISHABLE_KEY=
SUPABASE_SECRET_KEY=
SUPABASE_SERVICE_ROLE_KEY=
SUPABASE_BRANCH_MAP=Dhaka:BR001,Faridpur:BR002,Rajbari:BR003
```

Fill the publishable key and **one** server key from Supabase Dashboard → Project Settings → API Keys. Prefer a modern `sb_secret_` key in `SUPABASE_SECRET_KEY`; use `SUPABASE_SERVICE_ROLE_KEY` only for a legacy JWT key. The server sends modern keys only as `apikey`. Rotate any key that has been pasted into chat. `SUPABASE_BRANCH_MAP` maps local Django branch names to the existing Supabase branch codes. The verified codes above correspond to the project's three existing branches. Restart the API after editing the private file with `python start.py`.

Supabase Auth accounts do not receive MedLife staff permissions automatically. Create the Auth user in Supabase first, then deliberately link its UUID, email, role and local branch to a Django `User` account using the `link_supabase_staff` management command or Django administration. The command reads `MEDLIFE_LINK_USER_ID`, `MEDLIFE_LINK_EMAIL`, `MEDLIFE_LINK_ROLE` and `MEDLIFE_LINK_BRANCH` from its environment and refuses to change an existing account. New directory staff records are contact profiles only; they do not create Auth users or grant login roles. In `DEBUG=True`, seeded `@medlife.test` accounts can still sign in through the local Django fallback. Production sign-in requires a verified Supabase Auth identity linked to the assigned local role. Supabase patient sign-up completes the local profile only after the first verified sign-in.

Managers open **Workspace → CMS**. The Doctors and Staff tabs use `GET/POST /api/cms/doctors/`, `PATCH/DELETE /api/cms/doctors/<id>/`, `GET/POST /api/cms/staff/` and `PATCH/DELETE /api/cms/staff/<id>/`. Department choices use `GET /api/cms/departments/`. Django checks the signed-in manager's role and mapped branch on every request, validates inputs, and uses CSRF-protected sessions. Doctor deletion deactivates only that branch's assignment; staff deletion sets `is_active=false`. Both can be restored. Shared doctor profile fields are protected from branch-level edits; managers can update their own branch fee. Successful doctor reads and edits mirror profiles into local Django `Doctor` rows for scheduling; their local login accounts are inactive with unusable passwords.

With no server key or an invalid connection, the directory endpoints return an explicit error and the local clinic demo remains available. Hosted directory writes require a valid key and have not been live-tested in this handoff. No doctor or staff data was hard-deleted. Existing public directory rows are not bulk-imported into local clinical tables; managers' directory reads mirror doctor profiles and branch assignments locally. A hosted write and a local mirror update are separate operations; review a partial-write error before retrying. Production Supabase Auth password recovery and automatic doctor portal login linking are not yet configured. CMS site content (pages, sections, FAQs, announcements, menu and media) remains a separate administrator feature described below.

## Handoff
Open the whole directory in VS Code. The source includes generated fictional images, the dependency lockfile, requirements draft, migrations, tests, and AGENTS.md. Local credentials and installed packages are excluded. The Git remote is `https://github.com/sojol-bro/MedLife.git`.


## v0.2 page guide

If upgrading a local copy, back up your folder and extract the updated files over the same MedLife folder. Keep .env.medlife, backend/.env and the original Compose project name to reuse the Docker volume. Rebuild with python start.py. The current release applies local Django migrations for the directory mirror.

The frontend supports bookmarks and browser history using hash routes. Open /#/Doctors for the directory and /#/Departments to browse specialties. Click a doctor name for their profile and individual branch schedules. /#/Booking lets you choose a time before signing in. /#/Branches opens the centers and links to branch-specific appointments. /#/Diagnostics shows a sample catalogue. /#/About and /#/Contact cover the organization, reception locations and common questions. Signed-in patients can send a branch enquiry from Contact.

Use /#/Sign-in, /#/Register or /#/Reset for account access. Local debug accounts with deliverable email addresses can use the email-worker password reset; production Supabase Auth password recovery is not yet configured. Reset links expire after 30 minutes and are single-use. Treat links as private.

After login, /#/Overview changes by role. Patients can update their own contact number under Profile. Staff see only their assigned portal tabs. Managers can review their branch roster, recent visits, finances and analytics. The admin interface is at /admin/ using Django administration. Staff with admin access have a sidebar link. Use a separately created superuser for user, group and branch administration. Demo accounts do not grant superuser access.

## v0.3 navigation and support
Use the sticky header to explore care, diagnostic tests, branches and patient services. The workspace menu adapts to your role. Use click, hover, Tab, ArrowDown or Escape on desktop and an accordion on smaller screens. Specialty, doctor, branch and test links can be bookmarked.

The local database adds clinic.0002_support_requests. Docker startup applies this automatically. For manual development run python manage.py migrate in the local backend. For an existing installation keep your original local configuration, directory and Compose volume. Back up before upgrading. Existing Supabase databases still need an independent schema review.

1. As the patient, open Contact. Choose Dhaka, enter a fictional service question and send it.
2. In another browser profile sign in as manager and open Support. Reply to the new ticket. Only the assigned branch manager can reply.
3. Return to the patient portal to check Support and Notifications. Tickets refresh every ten seconds. Replies stay in the app.
4. Under Bills choose View statement. Published reports have an Open report button. The browser print dialog supports PDF output where available.
5. Filter Analytics by doctor or period. Browse sessions, search staff, audit actions, messages or transactions. Visit status filters operate on the loaded records described above.

To repeat the optional browser smoke test run a fresh local demo on 127.0.0.1 port 5173, install Python Playwright and its Chromium browser, and set DEMO_PASSWORD in the shell to the generated demo password. Run python tests/menu_and_support.py. This writes fictional support records. The backend test suite uses an isolated test database.

## CMS portal

### Dedicated admin sign-in

Open `http://localhost:5173/medlife_admin/` to sign in with a Django superuser. The local password fallback works only in `DEBUG=True` for `@medlife.test` accounts. A production superuser must be linked to a verified Supabase Auth identity. Successful sign-in opens `/medlife_admin/#/CMS`. Signing out ends the Django session and returns to the dedicated login page. The site-content CMS APIs require an active superuser independently of the frontend route. Login attempts are rate limited, CSRF is required, and the session cookie is HTTP-only with SameSite=Lax. HTTPS deployments use secure cookies.

For the local demo only, create an `@medlife.test` superuser with `python manage.py create_cms_admin` after privately setting `MEDLIFE_ADMIN_EMAIL` and `MEDLIFE_ADMIN_PASSWORD` in the command environment. The command refuses to run outside `DEBUG=True`, validates the password, and refuses to elevate or replace an existing account. Do not add these values to frontend files or commit them to source control.

The separate site-content CMS is available at `/medlife_admin/#/CMS` to active Django superusers when `CMS_ENABLED=1`. The editor provides page, section, FAQ, announcement, menu and public media controls. Pages and announcements support draft, published and archived states. Public content is served by `/api/cms/public/`. Draft pages and sections stay out of that response. The homepage hero, announcements, Contact FAQs and published menu links use this response with existing copy as a fallback.

The six models in `backend/clinic/cms_models.py` map to local `cms_pages`, `cms_sections`, `cms_media`, `faqs`, `announcements` and `cms_menu_items` tables with `managed=False`. Migration `clinic.0005_map_existing_cms_tables` records Django model state only. It does not create or alter CMS tables. This site-content CMS remains separate from the hosted doctor and staff directory CMS.

For an isolated Docker demonstration, run `python manage.py cms_setup_local` in the API container once. It creates the six tables only when the database host is local, the database name is `medlife`, debug is enabled, and none of the tables already exists. The local demo now has these tables and `CMS_ENABLED=1` in the private project-root `.env.medlife`. Use an `@medlife.test` local superuser for the debug-only admin sign-in.

Never run `cms_setup_local` against Supabase. The site-content CMS endpoints use Django session authentication and require a superuser for writes. Branch managers use the separate directory CMS instead. Site-content editors use `updated_at` checks to reject stale updates, but rollback history is unavailable.

For public CMS images, create and verify a **public** `cms-media` Storage bucket before using the Media tab. Set `SUPABASE_URL` and a server key in `backend/.env` or the project-root `.env.medlife`. The key is passed only to Django. The server accepts JPEG, PNG and WebP files up to 5 MB, generates random `cms/` object paths and requires alt text. The Media tab shows public object URLs. Keep `medical-reports` private and use short-lived signed URLs for authorized report views. The CMS Media tab does not accept clinical files. No bucket was created or changed by this work.

The CMS API routes are `/api/cms/public/`, `/api/cms/pages/`, `/api/cms/sections/`, `/api/cms/faqs/`, `/api/cms/announcements/`, `/api/cms/menu/` and `/api/cms/media/`. Item routes append an integer ID. Admin listing supports search, status filter and 25-item pages. Create, edit and delete actions require the Django session and CSRF token. The public route returns published pages and sections, published FAQs and menu items, and announcements active in the current time window.

Run `python manage.py check`, `python manage.py makemigrations --check`, and `python manage.py test` in the backend, then `npm run build` in the frontend. The local Docker equivalents are `docker compose --env-file .env.medlife exec api python manage.py check`, `docker compose --env-file .env.medlife exec api python manage.py makemigrations --check`, and `docker compose --env-file .env.medlife exec api python manage.py test`. The frontend build runs during `python start.py`.

## Gmail SMTP Setup and Email Notifications

Delivery is off on a fresh development installation. The application still records in-app notices. To enable email, use a Gmail account dedicated to MedLife. In Google Account settings, open Security, enable 2-Step Verification and complete enrollment. Open App Passwords, create one named MedLife and store it privately. Some Workspace policies and Advanced Protection accounts prevent App Passwords. [Googleâ€™s App Password instructions](https://support.google.com/accounts/answer/185833)

For Docker, add the following entries to the **project-root** `.env.medlife` created by `python start.py`. Preserve its existing database and Django entries. For manual development, put the same entries in `backend/.env` beside `manage.py`. The Git ignore rules cover both private files. Compose passes these values to Django and the worker. Keep them out of frontend files and Vite variables.

```dotenv
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
GMAIL_SENDER=
GMAIL_APP_PASSWORD=
BOOKING_EMAILS=1
FRONTEND_URL=http://localhost:5173
EMAIL_TEST_RECIPIENT=
```

Set `GMAIL_SENDER` to the complete Gmail address and `GMAIL_APP_PASSWORD` to its Google App Password. Set `FRONTEND_URL` to the portal origin recipients can reach. Localhost works for testing on the same computer. Use the public HTTPS origin for a hosted portal. The optional `EMAIL_TEST_RECIPIENT` is only for the explicit test-send command. Confirm ownership or obtain permission from the mailbox owner before configuring that address.

**Docker.** From the MedLife folder run:

```powershell
python start.py
docker compose --env-file .env.medlife ps
docker compose --env-file .env.medlife logs --tail 30 mailworker
```

Compose starts PostgreSQL, the API, web frontend and worker. The API applies migration `clinic.0004_booking_email_outbox`, which adds the delivery table and its indexes. Existing clinic records are preserved. To start the worker independently after initial setup, run `docker compose --env-file .env.medlife up -d mailworker`. Recreate both API and worker after changing environment values with `docker compose --env-file .env.medlife up -d api mailworker`.

**Manual development.** With the local PostgreSQL database and backend environment from the development section, run the following in `backend`:

```powershell
python manage.py migrate
python manage.py runserver
```

In a second backend terminal with the same virtual environment, run `python manage.py email_worker`. From `frontend`, run `npm ci` then `npm run dev`. For scheduled one-shot processing, use `python manage.py email_worker --once` to schedule reminders and drain due deliveries.

**Preview and test.** This command renders plain text and HTML and reports configuration readiness. It does not connect to Gmail.

```powershell
docker compose --env-file .env.medlife exec api python manage.py test_email --to recipient@example.com --dry-run
```

For manual development omit the Docker prefix. To verify real delivery, configure the authorized address in `EMAIL_TEST_RECIPIENT`, enable delivery, and replace `--dry-run` with `--send` using that exact address. A successful send means SMTP accepted the message. Check the mailbox to confirm receipt.

**Events and privacy.** Registration, confirmation, cancellation, rescheduling, session cancellation, queue position, reminders, publication, payment, refund and password reset share one outbox. The worker reads only committed events. Reminders are due during the hour before the visit. A queue alert is created when two waiting patients are ahead in appointment order. Reports and statements are viewed after sign-in. Missing, invalid and fictional `.test` addresses are skipped, including demo logins. Linked accounts supply addresses for reception bookings. Obsolete appointment alerts and expired reset requests are skipped. Password reset requests return a generic response and are rate limited. Each reset link expires after 30 minutes or a successful password change.

**Monitoring.** Open `/admin/clinic/bookingemail/` with a staff account holding the **Can view booking email** permission. Filter by event or status. The list shows attempts, creation, next attempt, delivery time and a sanitized error. Grant **Can retry failed email deliveries** to operators who should requeue failed rows. Select failed rows and use the retry action. The total attempt count is retained. Message bodies, recipient addresses, tokens and SMTP credentials are excluded from this interface.

**Troubleshooting.**

- Pending with zero attempts: check the worker process, `BOOKING_EMAILS`, and next-attempt time.
- Connection timeout or temporary SMTP rejection: check DNS and outbound TCP 587. The worker retries after 30 seconds, then 1, 2, 4 and 8 minutes before marking a sixth unsuccessful attempt failed.
- SMTP 535 or missing Gmail credentials: verify the sender and its App Password privately. Google revokes App Passwords after a Google Account password change. Recreate the containers after correcting configuration, then retry the failed rows. [Google Account Help](https://support.google.com/accounts/answer/185833)
- Skipped recipient: use a valid address on the patient's linked account. Historical skipped events stay skipped.
- To disable all outbound notifications, including resets, set `BOOKING_EMAILS=0` for **both** API and worker and restart them. New events are recorded as skipped; previously pending deliveries pause until enabled again.
- The database deduplicates each logical event and concurrent workers lock individual rows. SMTP can accept a message immediately before a worker disconnects or crashes. Retrying that ambiguous delivery can produce a duplicate despite its stable Message-ID.

