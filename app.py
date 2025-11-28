import os
import datetime

from flask import Flask, request, jsonify, render_template, session, redirect

from services.daily_tracker import init_db, add_meal, get_today_summary, get_history, set_daily_goal, get_daily_goal, delete_meal, get_today_by_meal_type
from services.nutrition_db import calc_calories, list_foods
from services.image_calorie_estimator import estimate_from_image
import sqlite3
from services.advice_engine import recommend_goal, generate_tips, categorize_slot, advise_schedule, get_default_schedule
from services.auth import init_auth_db, register_user, authenticate_user
from services.chatbot import reply_message
from services.smart_meal_planner import generate_full_day_plan, format_meal_plan, find_best_foods

app = Flask(__name__, static_folder='static', template_folder='templates')
app.secret_key = os.environ.get('SECRET_KEY', 'dev-secret')

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, 'uploads')
os.makedirs(UPLOAD_DIR, exist_ok=True)

# Initialize database
init_db(os.path.join(BASE_DIR, 'calories.db'))
init_auth_db(os.path.join(BASE_DIR, 'calories.db'))


def today_str():
    return datetime.date.today().isoformat()


@app.route('/')
def index():
    if not session.get('user'):
        return redirect('/auth?next=' + request.path)
    goal = get_daily_goal(os.path.join(BASE_DIR, 'calories.db'))
    return render_template('index.html', daily_goal=goal)


@app.route('/history')
def history_page():
    if not session.get('user'):
        return redirect('/auth?next=' + request.path)
    return render_template('history.html')

@app.route('/auth')
def auth_page():
    if session.get('user'):
        next_url = request.args.get('next') or '/'
        if not isinstance(next_url, str) or not next_url.startswith('/'):
            next_url = '/'
        return redirect(next_url)
    return render_template('auth.html')

@app.route('/health')
def health():
    return jsonify({"status": "ok"})


# API Endpoints
# Auth and Captcha
@app.route('/api/auth/session', methods=['GET'])
def api_auth_session():
    user = session.get('user')
    if user:
        return jsonify({'logged_in': True, 'user': user})
    return jsonify({'logged_in': False})


@app.route('/api/auth/register', methods=['POST'])
def api_auth_register():
    db_path = os.path.join(BASE_DIR, 'calories.db')
    data = request.get_json(force=True) or {}
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''
    next_url = (data.get('next') or '/')
    if not isinstance(next_url, str) or not next_url.startswith('/'):
        next_url = '/'
    try:
        user = register_user(db_path, username, password)
        session['user'] = {'id': user['id'], 'username': user['username']}
        return jsonify({'status': 'ok', 'user': session['user'], 'redirect': next_url})
    except ValueError as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/auth/login', methods=['POST'])
def api_auth_login():
    db_path = os.path.join(BASE_DIR, 'calories.db')
    data = request.get_json(force=True) or {}
    username = (data.get('username') or '').strip()
    password = data.get('password') or ''
    next_url = (data.get('next') or '/')
    if not isinstance(next_url, str) or not next_url.startswith('/'):
        next_url = '/'
    user = authenticate_user(db_path, username, password)
    if not user:
        return jsonify({'error': 'Invalid username or password'}), 400
    session['user'] = {'id': user['id'], 'username': user['username']}
    return jsonify({'status': 'ok', 'user': session['user'], 'redirect': next_url})

@app.route('/api/auth/logout', methods=['POST'])
def api_auth_logout():
    session.pop('user', None)
    return jsonify({'status': 'ok'})

@app.route('/api/foods', methods=['GET'])
def api_foods():
    return jsonify(list_foods())


@app.route('/api/today', methods=['GET'])
def api_today():
    db_path = os.path.join(BASE_DIR, 'calories.db')
    summary = get_today_summary(db_path, today_str())
    summary['goal'] = get_daily_goal(db_path)
    return jsonify(summary)

@app.route('/api/today/by_meal', methods=['GET'])
def api_today_by_meal():
    db_path = os.path.join(BASE_DIR, 'calories.db')
    result = get_today_by_meal_type(db_path, today_str())
    return jsonify(result)


@app.route('/api/add_meal', methods=['POST'])
def api_add_meal():
    db_path = os.path.join(BASE_DIR, 'calories.db')
    data = request.get_json(force=True)
    food = data.get('food')
    quantity = float(data.get('quantity', 0))
    unit = data.get('unit', 'g')
    date = data.get('date', today_str())
    if not food or quantity <= 0:
        return jsonify({'error': 'Invalid input'}), 400
    calories = calc_calories(food, quantity, unit)
    meal_type = (data.get('meal_type') or 'snacks').lower()
    if meal_type not in ['breakfast','lunch','dinner','snacks']:
        return jsonify({'error': 'Invalid meal_type'}), 400
    meal_id = add_meal(db_path, date, food, calories, quantity, unit, source='manual', meal_type=meal_type)
    return jsonify({'status': 'ok', 'meal_id': meal_id, 'calories': calories})


@app.route('/api/upload_image', methods=['POST'])
def api_upload_image():
    db_path = os.path.join(BASE_DIR, 'calories.db')
    if 'image' not in request.files:
        return jsonify({'error': 'No image file provided'}), 400
    file = request.files['image']
    if file.filename == '':
        return jsonify({'error': 'Empty filename'}), 400
    save_flag = request.form.get('save', 'false').lower() == 'true'
    filepath = os.path.join(UPLOAD_DIR, file.filename)
    file.save(filepath)
    results = estimate_from_image(filepath)
    # Optionally save the top result
    saved = None
    if save_flag and results:
        top = results[0]
        meal_id = add_meal(
            db_path,
            today_str(),
            top['food'],
            top['calories'],
            top['quantity'],
            top['unit'],
            source='image'
        )
        saved = {'meal_id': meal_id}
    return jsonify({'results': results, 'saved': saved})


@app.route('/api/goal', methods=['GET', 'POST'])
def api_goal():
    db_path = os.path.join(BASE_DIR, 'calories.db')
    if request.method == 'POST':
        data = request.get_json(force=True)
        goal = int(data.get('goal', 2000))
        set_daily_goal(db_path, goal)
        return jsonify({'status': 'ok', 'goal': goal})
    else:
        return jsonify({'goal': get_daily_goal(db_path)})


@app.route('/api/meal/<int:meal_id>', methods=['DELETE'])
def api_delete_meal(meal_id):
    db_path = os.path.join(BASE_DIR, 'calories.db')
    delete_meal(db_path, meal_id)
    return jsonify({'status': 'ok'})


@app.route('/api/history', methods=['GET'])
def api_history():
    db_path = os.path.join(BASE_DIR, 'calories.db')
    # Optional query params: start_date, end_date
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    history = get_history(db_path, start_date, end_date)
    return jsonify(history)


def _time_from_created(created_str: str):
    try:
        # Format from SQLite datetime('now'): YYYY-MM-DD HH:MM:SS
        return created_str[11:16]
    except Exception:
        return None


@app.route('/api/recommend_goal', methods=['POST'])
def api_recommend_goal():
    payload = request.get_json(force=True) or {}
    result = recommend_goal(payload)
    return jsonify(result)


@app.route('/api/suggestions', methods=['POST'])
def api_suggestions():
    db_path = os.path.join(BASE_DIR, 'calories.db')
    data = request.get_json(force=True) or {}
    target = (data.get('target') or 'maintain')
    profile = data.get('profile')
    tips = generate_tips(target, profile)

    # Build schedule advice for today from existing entries
    by_slot = {}
    with sqlite3.connect(db_path) as conn:
        rows = conn.execute(
            "SELECT created_at, food, calories, quantity, unit, source FROM meals WHERE date=?",
            (today_str(),)
        ).fetchall()
        for created_at, food, calories, quantity, unit, source in rows:
            t = _time_from_created(created_at)
            slot = categorize_slot(t)
            by_slot.setdefault(slot, []).append({
                'food': food,
                'calories': round(float(calories), 2),
                'quantity': float(quantity),
                'unit': unit,
                'source': source,
                'time': t
            })
    schedule_advice = advise_schedule(by_slot)
    return jsonify({'tips': tips, 'schedule_advice': schedule_advice})


@app.route('/api/schedule', methods=['GET'])
def api_schedule():
    db_path = os.path.join(BASE_DIR, 'calories.db')
    date = request.args.get('date') or today_str()

    by_slot = {}
    with sqlite3.connect(db_path) as conn:
        rows = conn.execute(
            "SELECT id, created_at, food, calories, quantity, unit, source FROM meals WHERE date=? ORDER BY created_at ASC",
            (date,)
        ).fetchall()
        for m_id, created_at, food, calories, quantity, unit, source in rows:
            t = _time_from_created(created_at)
            slot = categorize_slot(t)
            by_slot.setdefault(slot, []).append({
                'id': int(m_id),
                'food': food,
                'calories': round(float(calories), 2),
                'quantity': float(quantity),
                'unit': unit,
                'source': source,
                'time': t
            })

    schedule_template = get_default_schedule()
    schedule = []
    for s in schedule_template:
        items = by_slot.get(s['slot'], [])
        total_slot = round(sum(i['calories'] for i in items), 2) if items else 0.0
        schedule.append({
            'slot': s['slot'],
            'label': s['label'],
            'time': s['time'],
            'window': s['window'],
            'macro_focus': s['macro_focus'],
            'items': items,
            'total_calories': total_slot
        })

    advice = advise_schedule(by_slot)
    return jsonify({'date': date, 'schedule': schedule, 'advice': advice})


@app.route('/api/chat', methods=['POST'])
def api_chat():
    data = request.get_json(force=True) or {}
    message = (data.get('message') or '').strip()
    context = {'user': session.get('user')}
    result = reply_message(message, context)
    return jsonify(result)


# Smart Meal Planner Endpoints
@app.route('/api/meal_plan/generate', methods=['POST'])
def api_generate_meal_plan():
    """Generate a full day meal plan based on calorie targets"""
    data = request.get_json(force=True) or {}
    
    try:
        breakfast_cal = int(data.get('breakfast', 400))
        lunch_cal = int(data.get('lunch', 600))
        dinner_cal = int(data.get('dinner', 500))
        snacks_cal = int(data.get('snacks', 200))
        
        # Validate inputs
        if breakfast_cal < 100 or lunch_cal < 100 or dinner_cal < 100 or snacks_cal < 50:
            return jsonify({
                'error': 'Invalid calorie targets. Min: breakfast/lunch/dinner=100, snacks=50'
            }), 400
        
        plan = generate_full_day_plan(breakfast_cal, lunch_cal, dinner_cal, snacks_cal)
        
        return jsonify({
            'success': True,
            'plan': plan,
            'daily_total': plan['daily_total'],
            'formatted': format_meal_plan(plan)
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/meal_plan/suggest', methods=['POST'])
def api_suggest_foods():
    """Suggest foods for a specific meal type and calorie target"""
    data = request.get_json(force=True) or {}
    
    try:
        meal_type = (data.get('meal_type') or 'breakfast').lower()
        target_cal = int(data.get('target_calories', 400))
        num_items = int(data.get('num_items', 5))
        
        if meal_type not in ['breakfast', 'lunch', 'dinner', 'snacks']:
            return jsonify({'error': 'Invalid meal type'}), 400
        
        if target_cal < 50:
            return jsonify({'error': 'Target calories must be at least 50'}), 400
        
        suggestions = find_best_foods(meal_type, target_cal, num_items)
        
        return jsonify({
            'success': True,
            'meal_type': meal_type,
            'target_calories': target_cal,
            'suggestions': suggestions,
            'total_suggested': sum(f['total_calories'] for f in suggestions)
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500


if __name__ == '__main__':
    app.run(host="127.0.0.1", port=5000, debug=True)