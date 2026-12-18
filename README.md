# Spendly

A personal expense tracker web app built with Flask. Register, sign in, and add, edit and delete your expenses, with a profile page that summarises your spending by category and date range. All amounts are in Indian rupees (₹).

## Features

- Registration and login with hashed passwords (Flask signed session)
- Profile page with summary stats, a category breakdown and recent transactions
- Date range filter with presets on the profile page
- Add, edit and delete your own expenses
- Privacy policy and terms pages
- Analytics page (placeholder, "coming soon")

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python 3, Flask 3.1, Werkzeug |
| Templates | Jinja2 (server-side rendering) |
| Database | SQLite (Python's built-in `sqlite3`, no ORM) |
| Frontend | Plain HTML, CSS and JavaScript, Google Fonts |
| Testing | pytest, pytest-flask |
| Deployment | gunicorn on Railway |

## Project structure

```
spendly/
├── app.py              # Flask app and all routes (entry point)
├── requirements.txt    # Python dependencies
├── railway.json        # Railway start command (gunicorn)
├── database/
│   ├── db.py           # schema, seeding, get_db(), auth user lookups/inserts
│   └── queries.py      # profile queries and expense insert/update/delete
├── templates/          # Jinja2 pages, all extending base.html
├── static/
│   ├── css/            # style.css (global tokens) + per-page stylesheets
│   └── js/main.js
└── tests/              # pytest suite (conftest.py uses a temp database)
```

## Getting started

### Prerequisites

- Python 3.10 or newer
- Git

### 1. Clone the repository

```bash
git clone https://github.com/AbhijeetParaswar/spendly.git
cd spendly
```

### 2. Create and activate a virtual environment

```bash
python -m venv venv
```

Activate it:

| Shell | Command |
|---|---|
| macOS / Linux | `source venv/bin/activate` |
| Windows (PowerShell) | `venv\Scripts\Activate.ps1` |
| Windows (Command Prompt) | `venv\Scripts\activate.bat` |
| Windows (Git Bash) | `source venv/Scripts/activate` |

> Some Windows Python builds (MSYS2/MinGW) create `venv/bin/` instead of `venv/Scripts/`. If one path doesn't exist, use the other.

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

## Running the app

Flask serves both the backend and the frontend (templates and `static/`), so there is one server to start:

```bash
python app.py
```

It runs in debug mode on **http://127.0.0.1:5001** and reloads when you save a Python file. For template, CSS or JavaScript changes, refresh the browser. Stop it with `Ctrl + C`.

On first start the app creates `expense_tracker.db` and seeds a demo account:

- Email: `demo@spendly.com`
- Password: `demo123`

| Page | URL |
|---|---|
| Landing | `/` |
| Register / Login / Logout | `/register`, `/login`, `/logout` |
| Profile (sign-in required) | `/profile` |
| Add expense | `/expenses/add` |
| Edit / delete expense | `/expenses/<id>/edit`, `/expenses/<id>/delete` (POST) |
| Analytics | `/analytics` |
| Terms / Privacy | `/terms`, `/privacy` |

### Configuration

| Variable | Purpose |
|---|---|
| `SECRET_KEY` | Signs the session cookie. Falls back to a development-only key; always set it in production. |

## Running tests

```bash
python -m pytest                                 # all tests
python -m pytest tests/test_edit_expense.py      # one file
```

Tests run against a fresh seeded database in a temporary folder and never touch `expense_tracker.db`.

## Deployment (Railway)

`railway.json` starts the app with:

```
gunicorn app:app --bind 0.0.0.0:$PORT --workers 1
```

Set `SECRET_KEY` in the Railway service variables. The SQLite file lives in the project folder, which is not persistent on Railway: the database is recreated and reseeded on each deploy or restart unless you attach a volume.

## Roadmap

- [x] Database setup
- [x] Registration
- [x] Login and logout
- [x] Profile page design
- [x] Profile page backed by the database
- [x] Date filter on the profile page
- [x] Add expense
- [x] Edit expense
- [x] Delete expense
- [ ] Analytics
