# Lap Link (laplinkeg.com)

Bilingual (`ar` / `en`) e-commerce platform for laptops, electronics, and accessories in Egypt.

- **Live Domains:** `https://laplinkeg.com` · `https://www.laplinkeg.com`
- **Admin Panel:** `/manage_store/` (Django Unfold)
- **Healthcheck:** `/healthz`

---

## Tech Stack

| Layer | Technology |
| --- | --- |
| Backend | Python `3.12+`, Django `6.0.11`, Gunicorn (`gthread`, 2 workers, 8 threads) |
| Admin & Media | `django-unfold==0.98.0`, `pillow==13.0.0`, WhiteNoise `6.12.0` |
| Email | `django-anymail[resend]==15.0` |
| Database & Cache | SQLite (local), PostgreSQL via `psycopg[binary]>=3.1.18` & `dj-database-url==3.1.2` (prod), Redis/Celery (optional) |
| Frontend | Pre-built **Tailwind CSS `v3.4.19`** (`shop/static/shop/css/tailwind.css`), Alpine.js, HTMX, Swiper.js |
| Search | Hybrid keyword + Gemini semantic search (`gemini-embedding-001`) |
| Hosting | Railway (`railway.json`, `Procfile`, Nixpacks, `/healthz`) |

---

## Local Setup

1. **Clone the repository**
   ```bash
   git clone https://github.com/OmarAli4/laplink.git
   cd laplink
   ```

2. **Create and activate a virtual environment**
   - **Windows (PowerShell):**
     ```powershell
     python -m venv venv
     .\venv\Scripts\Activate.ps1
     ```
   - **macOS / Linux:**
     ```bash
     python3 -m venv venv
     source venv/bin/activate
     ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Create a local `.env` file** (never commit `.env` or `db.sqlite3`)
   See the environment variables table below for safe placeholder values.

5. **Compile translations, migrate, and run**
   ```bash
   python manage.py compile_translations
   python manage.py migrate
   python manage.py createsuperuser   # optional, for /manage_store/
   python manage.py runserver
   ```

---

## Environment Variables

Copy these names into your local `.env` (or Railway service variables). **Never commit real keys or secrets.**

| Variable | Example / Placeholder | Notes |
| --- | --- | --- |
| `SECRET_KEY` | `your-random-secret-key-here` | Required in production on Railway |
| `DEBUG` | `True` (local) / `False` (prod) | Defaults to `False` on Railway |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | Prod: `laplinkeg.com,www.laplinkeg.com,<railway-domain>` |
| `CSRF_TRUSTED_ORIGINS` | `http://127.0.0.1:8000` | Prod: `https://laplinkeg.com,https://www.laplinkeg.com` |
| `DATABASE_URL` | `postgresql://user:pass@host:5432/db` | Optional locally (defaults to `db.sqlite3`) |
| `SITE_URL` | `https://laplinkeg.com` | Canonical base URL for links, SEO, and emails |
| `GEMINI_API_KEY` | `your-gemini-api-key` | Optional for local dev; powers AI Finder & semantic search |
| `RESEND_API_KEY` | `re_your_resend_api_key` | Optional locally; sends transactional emails in prod |

Optional tuning variables used in `myshop/settings.py`: `SEARCH_ENABLE_SEMANTIC`, `SEARCH_ENABLE_LLM_FALLBACK`, `SEARCH_AUTO_INDEX_ON_SAVE`, `REDIS_URL`, `DEFAULT_FROM_EMAIL`, `LEGAL_PAGES_APPROVED`, `SECURE_SSL_REDIRECT`.

---

## Mandatory Team Guidelines

### 1. Design System — Apple-Style Monochrome
Keep storefront templates aligned with the palette in `tailwind.config.js`:
- Background / Soft surface: `#FFFFFF` (`surface`), `#F5F5F7` (`surface-soft`), `#E8E8ED` (`surface-hover`)
- Text: `#1D1D1F` (`ink`), `#111827` (`ink-strong`), `#6E6E73` (`ink-muted`)
- Accent links: `#0066CC` (`apple-link`), `#004C99` (`apple-link-hover`)

### 2. No UI Audio Effects
Hover, click, and HTMX sound effects are intentionally **disabled** (`tech_sound.js` must stay neutralized). Do not re-enable UI audio or re-introduce inline sound calls.

### 3. Tailwind CSS v3.4.19 (Pre-built)
Styles are compiled from `tailwind.config.js` into `shop/static/shop/css/tailwind.css`.
- After adding or modifying utility classes in `{shop,cart,orders,coupons,actions}/**/*.{html,py}`, rebuild:
  ```bash
  npx tailwindcss@3.4.19 -o shop/static/shop/css/tailwind.css --minify
  ```
  *(Without Node, use the standalone `tailwindcss v3.4` binary with the same flags.)*
- **Forbidden Tailwind v4-only classes** (do not use): `w-4.5`, `shadow-2xs`, `shadow-xs`, `blur-xs`, `duration-400`.

### 4. Mobile-First & Bilingual RTL / LTR
- Design and test **mobile-first (`360px` – `430px`)** with zero horizontal overflow.
- Every user-facing string must work in both Arabic (`ar`, RTL) and English (`en`, LTR), with timezone `Africa/Cairo`.
- After editing `locale/ar/LC_MESSAGES/django.po`, regenerate the compiled catalog:
  ```bash
  python manage.py compile_translations
  ```

### 5. Media Security Allowlist
- Only public storefront assets (product, banner, and brand images) are served publicly under `/media/`.
- Databases (`db.sqlite3`), backups, and customer payment proofs (`orders/payment_proofs/...`) must remain blocked from public `/media/` access and served only through authenticated staff views.

### 6. Deploy Safety
- **Never** re-add destructive or data-mutating startup scripts (`seed_subcategories`, `apply_standardized_names`, `apply_smart_prices`, `clean_dummy_data`, `reindex_search`) to `railway.json` or `Procfile`.
- Keep the startup command limited to:
  `compile_translations` → `collectstatic --noinput` → `migrate --noinput` → `gunicorn`.

---

## Conflict-Free Team Git Workflow

> **Rule:** Never push directly to `main` and **never use GitHub's web `Add files via upload`** on `main`. Enable **Branch Protection** on `main` (Settings → Branches → *Require a pull request before merging* + require CI checks to pass).

### Daily 4-Step Workflow
1. **Sync with latest `main`** before starting any task:
   ```bash
   git checkout main
   git pull origin main
   ```
2. **Create a personal feature branch:**
   ```bash
   git checkout -b <name>/<short-task>
   # e.g. omar/fix-checkout-copy or adham/home-banner
   ```
3. **Commit and push your branch:**
   ```bash
   git status
   git add <files>
   git commit -m "type(scope): clear summary"
   git push -u origin <name>/<short-task>
   ```
4. **Open a Pull Request** on GitHub against `main`, wait for CI checks to pass, review diffs, and merge.

### Avoiding Hard Merge Conflicts
Coordinate in team chat before editing any of these shared/generated files:
- **Django migrations** (`*/migrations/*.py`): Only one person creates a migration per app at a time; pull `main` and rebase/merge before running `makemigrations`.
- **Compiled Tailwind CSS** (`shop/static/shop/css/tailwind.css`): If two PRs touch templates, the second PR merges `main` and runs `npx tailwindcss@3.4.19 -o shop/static/shop/css/tailwind.css --minify` once.
- **Compiled translations** (`locale/ar/LC_MESSAGES/django.mo`): Do not hand-resolve `.mo` conflicts — resolve `django.po`, then re-run `python manage.py compile_translations`.

---

## Testing & Pre-Push Checklist

Before opening a Pull Request, run:

```bash
python manage.py compile_translations
python manage.py check
python manage.py test
```

Check before committing:
- [ ] No `.env`, `db.sqlite3`, API keys, or uploaded customer files staged (`git status`).
- [ ] `tailwind.css` rebuilt if template classes changed; no Tailwind v4 classes added.
- [ ] Tested on mobile viewport (`360px`–`430px`) in both `/ar/` (RTL) and `/en/` (LTR).
- [ ] `manage.py check` and `manage.py test` pass.

*(Note for Windows developers: if `PrivateFileTests.test_only_shop_images_are_public` raises `PermissionError [WinError 32]` during temporary directory cleanup, it is due to Windows holding open the `FileResponse` handle — all assertions inside the test pass and GitHub Actions CI runs on Ubuntu Linux.)*

---

## Deployment (Railway)

- Pushing/merging into `main` triggers an automatic Nixpacks build and deploy on Railway using `railway.json` and `Procfile`.
- Healthcheck endpoint: `/healthz` (timeout `120s`).
- Custom domains: `laplinkeg.com` and `www.laplinkeg.com`.
- After deploying sensitive changes, verify `/en/`, `/ar/`, `/healthz`, and `/manage_store/` return expected responses.
