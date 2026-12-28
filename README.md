# MedLife — Healthcare & Diagnostic Management System

Multi-branch healthcare and diagnostic center web application supporting doctor listings, slot-based appointments, rescheduling, cancellations, email notifications, and an interactive **CMS portal** backed by Supabase PostgreSQL and Supabase Storage.

## Tech Stack
- **Frontend:** React, Vite, TypeScript, Tailwind CSS, Lucide Icons
- **Backend:** Django REST Framework
- **Database:** Supabase PostgreSQL (with RLS, triggers, and transactional locking)
- **Storage:** Supabase Storage (`doctor-portraits`, `cms-media`, `medical-reports`, `patient-uploads`)

## Key Features
- **Booking & Concurrency Control:** Atomic database transactions (`transaction.atomic()` / `select_for_update()`), partial unique constraints, and idempotency keys to prevent double bookings on simultaneous clicks.
- **Duplicate Booking Guard:** Prevents booking the same doctor more than once per calendar day (`Asia/Dhaka`), shows a **Booked** badge, and frees the slot on cancellation.
- **Interactive CMS Portal (Role-Gated):**
  - **Dashboard:** Draft/published/archived counts, recent edits, and quick navigation.
  - **Pages & Sections:** Slug/JSON validation, live preview matching MedLife's design, and draft/preview/publish confirmation workflow.
  - **FAQs & Announcements:** Category/status filtering, scheduling (`starts_at` / `ends_at` in Bangladesh local time), and active-only public rendering.
  - **Mega Menu Manager:** Multi-column desktop preview, mobile accordion preview, and cycle/parent validation.
  - **Media Library:** Server-validated MIME/size uploads, required alt text, explicit delete confirmation, and safe failure recovery.
- **Planned / Upcoming:** Waitlists, auto slot release, queue-approaching alerts, doctor delay updates, QR check-in, and downloadable appointment slips.

## Supabase Schema & Storage Setup
Tables already provisioned in Supabase:
- `cms_pages`, `cms_sections`, `cms_media`, `faqs`, `announcements`, `cms_menu_items`
- User references in `cms_media` and `announcements` use `UUID` referencing `auth.users(id)`.

Storage buckets & privacy:
- `doctor-portraits` — Public (doctor profile photos)
- `cms-media` — Public (banners, service assets, CMS media)
- `medical-reports` — Private (signed URLs via Django backend only)
- `patient-uploads` — Private (signed URLs via Django backend only)

> **Security Note:** Never expose Supabase `service_role` keys in the frontend or store clinical records in public buckets. Enforce role/branch permissions in Django on every endpoint.

## Roles & Access
- **Admin / Superuser:** Global CMS configuration and all branches.
- **Manager / Authorized Editor:** Scoped CMS edits (if branch ownership is configured).
- **Patient / Doctor / Receptionist / Lab / Reviewer / Finance:** No CMS write access unless explicitly authorized.

## Local Setup & Commands
```bash
# 1. Configure environment (.env.medlife / backend & frontend .env)
# 2. Start / run project (or use Docker via compose.yaml)
python start.py

# Backend checks & tests (do not run unreviewed migrations on live Supabase)
python manage.py check
python manage.py makemigrations --check
python manage.py test

# Frontend build
npm run build
