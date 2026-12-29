# FeatureSense Pro — Product Feature Intelligence

A modern, multi-page product-analytics platform built with **Python, Streamlit, Pandas and Plotly**.
It turns raw user-activity records into feature adoption, engagement, retention and trend insights — with
user accounts, CSV upload, global filters and downloadable reports.

## Quick start

**Windows:** double-click `run_featuresense.bat` (creates a virtual environment, installs packages, starts the app).
**Mac / Linux:** `./run_featuresense.sh`

Or manually (Python 3.10+):
```bash
python -m venv .venv
# Windows:  .venv\Scripts\activate        macOS/Linux:  source .venv/bin/activate
pip install -r requirements.txt
python -m streamlit run app.py
```
Open http://localhost:8501.

## Signing in

| Account | Username | Password | Role |
|---|---|---|---|
| Demo analyst | `demo` | `Demo@12345` | analyst |
| Administrator | `admin` | `Admin@12345` | admin |

* **Change the admin password** on the *Account* page after first login (a banner reminds you), or set it
  before the first run: `FEATURESENSE_ADMIN_PASSWORD=YourStrongPass1`.
* Anyone can **create an account** from the sign-in screen.
* Hide the demo hint on the login page with `FEATURESENSE_HIDE_DEMO_HINT=1`.
* Accounts live in a local SQLite file `data/featuresense_users.db`, created on first run (delete it to reset all accounts).
* Locked out? `python manage_users.py reset admin` (also `list` and `create`).

## Pages

| Page | What it does |
|---|---|
| **Overview** | KPI cards with last-30d-vs-previous-30d change chips, adoption bars, usage share, active-users trend, key observations |
| **Feature Explorer** | Click a bar (or use the dropdown) to inspect one feature: KPIs, usage trend, event types, weekday pattern, usage distribution, top users, CSV download |
| **Engagement & Retention** | Active users, new vs returning, DAU/MAU stickiness, first-seen **cohort retention heatmap**, feature adoption vs retention label, engagement depth |
| **Trends** | Daily / weekly / monthly lines for any features and metric, moving average, range slider, first-vs-last-period change |
| **Compare Features** | Pick any two features: metric table, winners, gap size, "worth investigating", user overlap, side-by-side charts |
| **Insights Centre** | Transparent rule-based observations, each with its rule and evidence; thresholds are adjustable |
| **Data Centre** | Drag-and-drop CSV upload, preview, detected users/features, missing-value and duplicate checks, clear errors, switch sample ↔ uploaded, reset |
| **Reports** | Filtered CSV, feature-summary CSV, Excel workbook (6 sheets), PDF report with KPIs, charts and observations |
| **Account** | Profile and password change; admins manage roles, deactivate users, reset passwords and see sign-in activity |

**Global filters** (sidebar): date range, features, one user or all users, and usage level (Low / Medium / High).
Every KPI, chart, insight and export uses the *currently active dataset and filters*.

## CSV format

Required: `user_id`, `feature_name`, `event_date`.
Optional: `session_id`, `event_type`, `usage_count` (defaults to 1), `retained_30d` (true/false, 1/0, yes/no).
Common aliases (`user`, `feature`, `date`, `timestamp`, `usage`, …) and `;`-separated files are accepted.
A template can be downloaded from the Data Centre.

## How the analytics are defined

* **Adoption %** = users who used the feature ÷ unique users in the current selection.
* **Avg. usage per user** = total usage ÷ users of that feature.
* **Change chips** compare the last N days with the N days before, inside the selected range (N = min(30, half the range)).
* **Cohort retention** = share of users first seen in a period who are active again k periods later. No signup date is
  supplied, so this is *first-seen* retention, not true signup-cohort retention.
* **Insights** are rules such as "adoption ≥ 80%" or "active users changed by more than ±10%". They state what the data
  shows and never claim a cause. Retention comparisons are associations, not causation.

## Security notes

* Passwords are hashed with salted PBKDF2-HMAC-SHA256 (240k iterations); plain text is never stored.
* 5 wrong passwords lock an account for 5 minutes; inputs are validated; user-supplied text shown in HTML is escaped.
* A session lasts until sign-out or browser refresh (a refresh signs you out — a deliberately simple design).
* For a real deployment add HTTPS (reverse proxy), a proper identity provider and a server database.

## Project structure
```
app.py                 entry point: login gate, navigation, global filters
featuresense/          auth · data · metrics · insights · reports · ui
views/                 one file per page (+ login)
data/                  sample_user_activity.csv (synthetic ShopSphere-style data)
tests/test_core.py     13 unit tests →  python -m unittest discover -s tests
manage_users.py        command-line user management
sql/schema.sql         optional MySQL schema idea (not connected)
```

## Limitations (be upfront about these in interviews)
* Sample data is synthetic; usage is not proof that a feature is valuable.
* Uploaded data lives in the session only and is not saved to a database.
* Cohort retention is first-seen based, and the latest period may be incomplete.
* The sample data's last 30 days show lower activity than the 30 before, so the dashboard flags a decline. That comes
  from this synthetic dataset, not from a bug.
