# Calorie Tracker (Flask + HTML/CSS/JS)

A simple, full-stack calorie tracker with:
- Image upload to estimate calories (heuristic demo)
- Manual meal entries with unit conversions
- Daily goal tracking with progress
- Daily summary and deletions
- History view with date range filters
- SQLite persistence

## Project Structure

```
Calory Calculate/
├─ app.py                       # Flask app entrypoint
├─ requirements.txt             # Python deps
├─ services/                    # User-defined modules
│  ├─ __init__.py
│  ├─ daily_tracker.py          # SQLite CRUD: meals, goal, history
│  ├─ nutrition_db.py           # Food catalog & calorie conversions
│  └─ image_calorie_estimator.py# Image heuristics → food & kcal suggestions
├─ templates/
│  ├─ index.html                # Dashboard: today, manual, upload
│  └─ history.html              # History: date range & list
└─ static/
   ├─ css/styles.css            # Modern responsive UI
   └─ js/app.js                 # Frontend logic & API calls
```

## Features
- Today dashboard: total kcal, progress to goal, meals list (delete)
- Set daily goal (kcal)
- Manual meal entry: food, quantity, unit
- Image upload: get suggestions with confidence, optional auto-save top result
- History: browse past days with totals

## Requirements
- Windows + PowerShell
- Python 3.9+ installed and available as `python`

## Setup (Windows)
1) Open PowerShell
2) Navigate to project folder:
   ```
   cd "c:\Calory Calculate"
   ```
3) Create & activate virtual environment:
   ```
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
4) Upgrade pip (recommended):
   ```
   python -m pip install --upgrade pip
   ```
5) Install dependencies:
   ```
   pip install -r requirements.txt
   ```

## Run
1) Start the Flask server:
   ```
   python app.py
   ```
2) Open the app in your browser:
   - http://127.0.0.1:5000/
   - http://localhost:5000/

The server runs in debug mode for development. To stop, press Ctrl+C in PowerShell.

## How to Use
- Dashboard
  - Today\'s Summary: shows today\'s total kcal and progress to daily goal
  - Set Daily Goal: enter kcal and \"Save Goal\"
  - Add Meal Manually: choose food, quantity, unit → \"Add Meal\"
  - Estimate from Image: choose image → \"Upload & Estimate\"; optionally \"Save top result automatically\"
  - Today\'s Meals: delete an entry with the red \"Delete\" button
- History
  - Choose Start/End dates (optional) → \"Refresh\"

## API Endpoints
- GET `/api/foods` → list of foods
- GET `/api/today` → today summary: `{date, total_calories, items[], goal}`
- POST `/api/add_meal` → body: `{food, quantity, unit}` → adds meal
- POST `/api/upload_image` multipart form: `image` file, `save=true|false` → returns suggestions and optionally saves top result
- GET `/api/goal` → `{goal}`
- POST `/api/goal` → body: `{goal}` → set daily goal
- DELETE `/api/meal/<id>` → delete a meal
- GET `/api/history?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD` → list of day summaries with items

## User-Defined Modules
- `services/daily_tracker.py`
  - `init_db(db_path)`: initialize SQLite schema & default goal
  - `add_meal(...)`, `delete_meal(...)`
  - `get_today_summary(db_path, date)`
  - `set_daily_goal(db_path, goal)`, `get_daily_goal(db_path)`
  - `get_history(db_path, start_date, end_date)`
- `services/nutrition_db.py`
  - `FOODS`: demo nutrition database
  - `calc_calories(food, quantity, unit)`: supports `g`, `serving`, `piece`, `slice`, `cup`
  - `list_foods()`: returns supported foods & metadata
- `services/image_calorie_estimator.py`
  - `estimate_from_image(path)`: heuristic suggestions based on filename hints & dominant color; returns list of `{food, calories, quantity, unit, confidence}`

## Editing the Food Catalog
Edit `services/nutrition_db.py` → `FOODS` dict. Example entry:
```python
"apple": {"calories_per_100g": 52, "grams_per_serving": 182, "display": "Apple"}
```
- `calories_per_100g`: kcal per 100 grams
- `grams_per_serving`: typical serving mass in grams
- `display`: friendly name shown in UI

## Notes
- Image estimation is demo-quality (no external ML). You can integrate a real model or API later by replacing `estimate_from_image(..)`.
- Data is stored in `calories.db` in the project folder (created automatically).
- Do not commit any API keys or secrets.

## Troubleshooting
- If `pip` or `python` is not found, ensure Python is installed and on PATH.
- If the server does not start, confirm dependencies installed: `pip install -r requirements.txt`.
- If images fail to open, verify file type and try a different image.