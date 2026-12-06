# Spendly

A personal expense tracker web app built with Flask. Users will be able to register, log in, and add, edit and delete their expenses.

> **Status:** early stage. The landing, register and login pages are designed; authentication, the database and expense features are still being built step by step.

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python 3, Flask 3.1, Werkzeug |
| Templates | Jinja2 (server-side rendering) |
| Database | SQLite (Python's built-in `sqlite3`) |
| Frontend | Plain HTML, CSS and JavaScript, Google Fonts |
| Testing | pytest, pytest-flask |

## Project structure   

```
spendly/
├── app.py              # Flask app and all routes (entry point)
├── requirements.txt    # Python dependencies
├── database/
│   ├── __init__.py
│   └── db.py           # get_db(), init_db(), seed_db() (to be implemented)
├── templates/          # Jinja2 HTML pages
│   ├── base.html       # shared layout: navbar, footer, CSS/JS
│   ├── landing.html
│   ├── register.html
│   └── login.html
└── static/
    ├── css/style.css
    └── js/main.js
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

Spendly has **no separate frontend server**. Flask runs the backend and also serves the frontend: it renders the HTML templates and serves the CSS and JavaScript from `static/`. Starting the backend starts the whole app.

### Start the backend (and frontend)

With the virtual environment activated:

```bash
python app.py
```

The server starts in debug mode on port **5001**:

```
 * Running on http://127.0.0.1:5001
```

### Open the frontend

Open **http://127.0.0.1:5001** in your browser.

| Page | URL |
|---|---|
| Landing page | http://127.0.0.1:5001/ |
| Register | http://127.0.0.1:5001/register |
| Login | http://127.0.0.1:5001/login |

Debug mode reloads the server automatically when you save a Python file. For changes to templates, CSS or JavaScript, just refresh the browser.

### Stop the server

Press `Ctrl + C` in the terminal where it is running.

## Running tests

```bash
pytest
```

(No tests have been written yet.)

## Roadmap

- [ ] Step 1: Database setup (`database/db.py`)
- [ ] Registration and login
- [ ] Step 3: Logout
- [ ] Step 4: Profile page
- [ ] Step 7: Add expense
- [ ] Step 8: Edit expense
- [ ] Step 9: Delete expense
