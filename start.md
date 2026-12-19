# How to start Spendly

Quick steps to run the Spendly expense tracker on your machine.

## 1. Requirements

- Python 3.10 or newer
- Git

## 2. Get the code

```bash
git clone https://github.com/AbhijeetParaswar/spendly.git
cd spendly
```

## 3. Create a virtual environment

```bash
python -m venv venv
```

Activate it:

| System | Command |
|---|---|
| Windows (PowerShell) | `venv\Scripts\Activate.ps1` |
| Windows (cmd) | `venv\Scripts\activate.bat` |
| Git Bash / MinGW Python | `source venv/bin/activate` |
| macOS / Linux | `source venv/bin/activate` |

Note: with MinGW Python on Windows the venv uses `venv/bin/` instead of `venv/Scripts/`. You can skip activation and call the interpreter directly, e.g. `venv/bin/python`.

## 4. Install dependencies

```bash
python -m pip install -r requirements.txt
```

## 5. Run the app

```bash
python app.py
```

Open http://127.0.0.1:5001 in your browser. The server runs in debug mode and reloads when you change code.

On first start the app creates `expense_tracker.db` and fills it with demo data.

## 6. Sign in with the demo account

- Email: `demo@spendly.com`
- Password: `demo123`

Or register a new account from the sign-up page. All amounts are in Indian rupees (₹).

## 7. Run the tests (optional)

```bash
python -m pytest
```

Tests use a temporary database, so they never touch `expense_tracker.db`.

## Optional: secret key

For anything beyond local development, set a `SECRET_KEY` environment variable before starting:

```bash
# Git Bash / macOS / Linux
export SECRET_KEY="change-me"

# PowerShell
$env:SECRET_KEY = "change-me"
```

## Reset the database

Stop the server, delete `expense_tracker.db`, and start the app again. It will be recreated with fresh demo data.
