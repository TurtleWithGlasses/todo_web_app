from flask import Blueprint, render_template, request, jsonify
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.models import Base, Task
from app.utils import (
    load_tasks, add_task, update_task_text, delete_task,
    toggle_task_status, reset_all_tasks,
    get_current_month, initialize_month, get_available_months,
    load_daily_tasks, add_daily_task, update_daily_task,
    delete_daily_task, set_daily_task_status, get_daily_stats,
    get_weekly_stats, get_analysis, move_daily_task, duplicate_daily_task,
    create_repeat_tasks, delete_repeat_group, delete_repeat_group_after,
    update_repeat_group, get_month_dots,
    load_categories, add_category, update_category, delete_category,
    seed_categories, get_setting, set_setting,
    search_task_entities, get_task_history,
    get_daily_task, count_task_occurrences, rename_task_entity,
    split_task_entity, set_task_parent, get_task_lineage,
    normalize_title, get_month_task_history, get_month_task_summary,
    get_year_overview, get_task_years,
    get_overdue_daily, clean_email_link, set_month_task_category,
    update_task_entity,
    list_month_task_entities, count_month_task_occurrences,
    rename_month_task_entity, split_month_task,
)
import json

main = Blueprint("main", __name__)

engine = create_engine("sqlite:///todo.db", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)
Base.metadata.create_all(engine)
for _stmt in [
    "ALTER TABLE daily_tasks ADD COLUMN repeat_group_id INTEGER",
    "ALTER TABLE tasks ADD COLUMN month VARCHAR",
    "ALTER TABLE daily_tasks ADD COLUMN email_link VARCHAR",
    "ALTER TABLE tasks ADD COLUMN category VARCHAR",
]:
    try:
        with engine.begin() as _conn:
            _conn.execute(text(_stmt))
    except Exception:
        pass
from datetime import date as _date
_cur_month = _date.today().strftime("%Y-%m")
with engine.begin() as _conn:
    _conn.execute(text(f"UPDATE tasks SET month = '{_cur_month}' WHERE month IS NULL OR month = ''"))
seed_categories()

@main.route("/")
def index():
    return render_template("index.html")

@main.route("/tasks", methods=["GET"])
def get_tasks():
    month = request.args.get("month") or get_current_month()
    if month >= get_current_month():
        initialize_month(month)
    tasks = load_tasks(month)
    return jsonify([
        {
            "id": task.id,
            "text": task.text,
            "data_status": task.data_status,
            "work_status": task.work_status,
            "position": task.position,
            "category": task.category or "",
            # Identity key, so the client never reimplements the folding
            "key": normalize_title(task.text),
        }
        for task in tasks
    ])

@main.route("/task-category", methods=["POST"])
def task_category():
    # Set a TaskFlow task's category in every month it appears
    data = request.get_json() or {}
    key = (data.get("key") or "").strip()
    category = (data.get("category") or "").strip()
    if not key:
        return jsonify({"success": False, "error": "key required"}), 400
    if category and category not in {c.name for c in load_categories()}:
        return jsonify({"success": False, "error": "unknown category"}), 400
    return jsonify({"success": True, "updated": set_month_task_category(key, category)})

@main.route("/task-history", methods=["GET"])
def task_history():
    """Every month one TaskFlow task has run, plus headline counts."""
    key = request.args.get("key", "")
    if not key:
        return jsonify({"error": "key required"}), 400
    return jsonify({
        "summary": get_month_task_summary(key),
        "months":  get_month_task_history(key),
    })

@main.route("/year-overview", methods=["GET"])
def year_overview():
    """Every task that ran in a year, month by month."""
    from datetime import date as _d
    year = request.args.get("year", type=int) or _d.today().year
    return jsonify(get_year_overview(year))

@main.route("/task-years", methods=["GET"])
def task_years():
    return jsonify(get_task_years())

@main.route("/task-entities", methods=["GET"])
def task_entities():
    return jsonify(list_month_task_entities())

@main.route("/task-count", methods=["GET"])
def task_count():
    """Months a rename would touch, for the confirmation prompt."""
    return jsonify({"count": count_month_task_occurrences(request.args.get("text", ""))})

@main.route("/task-rename", methods=["POST"])
def task_rename():
    """Retitle a task across every month. Merging passes the target's title."""
    data = request.get_json() or {}
    old = (data.get("old_text") or "").strip()
    new = (data.get("new_text") or "").strip()
    if not old or not new:
        return jsonify({"success": False, "error": "old_text and new_text required"}), 400
    return jsonify({"success": True, "renamed": rename_month_task_entity(old, new)})

@main.route("/task-split/<int:id>", methods=["POST"])
def task_split(id):
    """Peel one month (optionally that month onward) off under a new name."""
    data = request.get_json() or {}
    new = (data.get("new_text") or "").strip()
    if not new:
        return jsonify({"success": False, "error": "new_text required"}), 400
    return jsonify({"success": True,
                    "split": split_month_task(id, new, bool(data.get("include_later")))})

@main.route("/months", methods=["GET"])
def months():
    return jsonify(get_available_months())

@main.route("/add", methods=["POST"])
def add():
    data = request.get_json()
    task_text = data.get("task")
    month = data.get("month") or get_current_month()
    if task_text:
        task = add_task(task_text, month)
        return jsonify({
            "success": True,
            "id": task.id,
            "text": task.text,
            "data_status": task.data_status,
            "work_status": task.work_status
        })
    return jsonify({"success": False}), 400

@main.route("/delete/<int:id>", methods=["POST"])
def delete(id):
    delete_task(id)
    return jsonify({"success": True})

@main.route("/edit", methods=["POST"])
def edit():
    data = request.get_json()
    update_task_text(data["id"], data["new_text"])
    return jsonify({"success": True})

@main.route("/toggle/<int:id>/<column>", methods=["POST"])
def toggle(id, column):
    toggle_task_status(id, column)
    return jsonify({"success": True})

@main.route("/reset", methods=["POST"])
def reset():
    data = request.get_json() or {}
    month = data.get("month") or get_current_month()
    reset_all_tasks(month)
    return jsonify({"success": True})

@main.route("/move", methods=["POST"])
def move():
    data = request.get_json()
    task_id = data["id"]
    direction = data["direction"]

    with SessionLocal() as db:
        task = db.get(Task, task_id)
        if not task:
            return jsonify({"success": False}), 404
        tasks = db.query(Task).filter(Task.month == task.month).order_by(Task.position).all()
        task_ids = [t.id for t in tasks]
        index = task_ids.index(task_id)
        swap_index = index - 1 if direction == "up" else index + 1
        if 0 <= swap_index < len(tasks):
            tasks[index].position, tasks[swap_index].position = tasks[swap_index].position, tasks[index].position
            db.commit()

    return jsonify({"success": True})

@main.route("/reorder", methods=["POST"])
def reorder():
    """Update task positions based on drag-and-drop order"""
    data = request.get_json()
    task_ids = data.get("order", [])

    with SessionLocal() as db:
        for position, task_id in enumerate(task_ids):
            task = db.query(Task).filter(Task.id == task_id).first()
            if task:
                task.position = position
        db.commit()

    return jsonify({"success": True})


# --- Daily task routes ---

@main.route("/daily")
def daily():
    return render_template("daily.html")

@main.route("/daily/tasks", methods=["GET"])
def daily_get_tasks():
    date = request.args.get("date")
    if not date:
        return jsonify({"error": "date required"}), 400
    tasks = load_daily_tasks(date)
    return jsonify([
        {
            "id": t.id,
            "title": t.title,
            "description": t.description,
            "time": t.time,
            "category": t.category,
            "priority": t.priority,
            "status": t.status,
            "date": t.date,
            "position": t.position,
            "repeat_group_id": t.repeat_group_id,
            "email_link": t.email_link or "",
            # Identity key, computed server-side so the client never has to
            # reimplement the Turkish-aware folding and drift from it.
            "key": normalize_title(t.title),
        }
        for t in tasks
    ])

@main.route("/daily/add", methods=["POST"])
def daily_add():
    data = request.get_json()
    required = ("title", "date")
    if not all(data.get(k) for k in required):
        return jsonify({"success": False, "error": "title and date are required"}), 400
    link = clean_email_link(data.get("email_link"))
    if link is None:
        return jsonify({"success": False, "error": "invalid email_link"}), 400
    task = add_daily_task(
        title=data["title"],
        description=data.get("description", ""),
        time=data.get("time", ""),
        category=data.get("category", ""),
        priority=data.get("priority", "orta"),
        date=data["date"],
        email_link=link,
    )
    return jsonify({
        "success": True,
        "id": task.id,
        "title": task.title,
        "description": task.description,
        "time": task.time,
        "category": task.category,
        "priority": task.priority,
        "status": task.status,
        "date": task.date,
        "position": task.position,
        "email_link": task.email_link or "",
    })

@main.route("/daily/edit/<int:id>", methods=["POST"])
def daily_edit(id):
    data = request.get_json()
    allowed = {"title", "description", "time", "category", "priority", "email_link"}
    fields = {k: v for k, v in data.items() if k in allowed}
    if "email_link" in fields:
        fields["email_link"] = clean_email_link(fields["email_link"])
        if fields["email_link"] is None:
            return jsonify({"success": False, "error": "invalid email_link"}), 400

    # Title is identity: renaming re-identifies the task, so it always
    # applies to every occurrence. The repeat-group checkbox still
    # governs the remaining, per-day fields.
    renamed = 0
    new_title = fields.pop("title", None)
    current = get_daily_task(id)

    # "Tum ogeleri degistir": apply to every occurrence of the task. Done
    # before any rename, while the rows still share the current title.
    updated = 0
    if data.get("apply_to_entity") and current and fields:
        updated = update_task_entity(current["title"], **fields)
        fields = {}

    if new_title is not None:
        new_title = (new_title or "").strip()
        if current and new_title and new_title != current["title"]:
            renamed = rename_task_entity(current["title"], new_title)

    if fields:
        if data.get("apply_to_group") and data.get("group_id"):
            update_repeat_group(data["group_id"], **fields)
        else:
            update_daily_task(id, **fields)
    return jsonify({"success": True, "renamed": renamed, "updated": updated})

@main.route("/daily/status/<int:id>", methods=["POST"])
def daily_status(id):
    data = request.get_json()
    status = data.get("status")
    valid = {"yapılacak", "yapılıyor", "tamamlandı"}
    if status not in valid:
        return jsonify({"success": False, "error": "invalid status"}), 400
    set_daily_task_status(id, status)
    return jsonify({"success": True})

@main.route("/daily/delete/<int:id>", methods=["POST"])
def daily_delete(id):
    delete_daily_task(id)
    return jsonify({"success": True})

@main.route("/daily/tasks/<int:id>/move", methods=["POST"])
def daily_move(id):
    data = request.get_json()
    date = data.get("date")
    if not date:
        return jsonify({"success": False, "error": "date required"}), 400
    time = data.get("time") or None
    move_daily_task(id, date, new_time=time)
    return jsonify({"success": True})

@main.route("/daily/tasks/<int:id>/duplicate", methods=["POST"])
def daily_duplicate(id):
    data = request.get_json()
    date = data.get("date")
    if not date:
        return jsonify({"success": False, "error": "date required"}), 400
    time = data.get("time") or None
    title = data.get("title") or None
    task = duplicate_daily_task(id, date, new_time=time, new_title=title)
    if not task:
        return jsonify({"success": False, "error": "task not found"}), 404
    return jsonify({"success": True, "id": task.id})

@main.route("/daily/tasks/<int:id>/repeat", methods=["POST"])
def daily_repeat(id):
    data = request.get_json()
    dates = data.get("dates", [])
    if not dates:
        return jsonify({"success": False, "error": "dates required"}), 400
    time = data.get("time", "")
    group_id = create_repeat_tasks(id, dates, time)
    if group_id is None:
        return jsonify({"success": False, "error": "task not found"}), 404
    return jsonify({"success": True, "group_id": group_id})

@main.route("/daily/repeat-group/<int:group_id>", methods=["DELETE"])
def daily_delete_repeat_group(group_id):
    # ?after=YYYY-MM-DD trims the series instead of deleting the whole group
    after = request.args.get("after")
    if after:
        deleted = delete_repeat_group_after(group_id, after)
        return jsonify({"success": True, "deleted": deleted})
    delete_repeat_group(group_id)
    return jsonify({"success": True})

@main.route("/daily/task-search", methods=["GET"])
def daily_task_search():
    """Tasks grouped by normalized title, newest/most-frequent first."""
    return jsonify(search_task_entities(request.args.get("q", "")))

@main.route("/daily/task-history", methods=["GET"])
def daily_task_history():
    """Every occurrence of one task entity (key = normalized title)."""
    key = request.args.get("key", "")
    if not key:
        return jsonify({"error": "key required"}), 400
    return jsonify(get_task_history(key))

@main.route("/daily/task-split/<int:id>", methods=["POST"])
def daily_task_split(id):
    """Peel this occurrence (optionally plus later ones) into its own task."""
    data = request.get_json() or {}
    new_title = (data.get("new_title") or "").strip()
    if not new_title:
        return jsonify({"success": False, "error": "new_title required"}), 400
    n = split_task_entity(id, new_title, bool(data.get("include_later")))
    return jsonify({"success": True, "split": n})

@main.route("/daily/task-lineage", methods=["GET"])
def daily_task_lineage():
    """Ancestor chain and direct revisions of one task."""
    key = request.args.get("key", "")
    if not key:
        return jsonify({"error": "key required"}), 400
    return jsonify(get_task_lineage(key))

@main.route("/daily/task-parent", methods=["POST"])
def daily_task_parent():
    """Mark a task as a revision of another; omit parent_title to clear it."""
    data = request.get_json() or {}
    child = (data.get("child_title") or "").strip()
    if not child:
        return jsonify({"success": False, "error": "child_title required"}), 400
    parent = (data.get("parent_title") or "").strip() or None
    ok = set_task_parent(child, parent)
    if not ok:
        return jsonify({"success": False, "error": "invalid link (would create a cycle)"}), 400
    return jsonify({"success": True})

@main.route("/daily/task-count", methods=["GET"])
def daily_task_count():
    """Rows a rename of this task would touch, for the confirmation prompt."""
    return jsonify({"count": count_task_occurrences(request.args.get("title", ""))})

@main.route("/daily/task-rename", methods=["POST"])
def daily_task_rename():
    """Retitle a whole task. Merging is the same operation: rename A to B's title."""
    data = request.get_json() or {}
    old = (data.get("old_title") or "").strip()
    new = (data.get("new_title") or "").strip()
    if not old or not new:
        return jsonify({"success": False, "error": "old_title and new_title required"}), 400
    return jsonify({"success": True, "renamed": rename_task_entity(old, new)})

@main.route("/daily/timer-state", methods=["GET"])
def timer_state_get():
    raw = get_setting("pomodoro_state")
    try:
        return jsonify(json.loads(raw) if raw else {})
    except Exception:
        return jsonify({})

@main.route("/daily/timer-state", methods=["POST"])
def timer_state_set():
    set_setting("pomodoro_state", json.dumps(request.get_json() or {}))
    return jsonify({"success": True})

@main.route("/daily/overdue", methods=["GET"])
def daily_overdue():
    """Unfinished tasks from dates before the client's today.

    The date comes from the browser rather than the server so the cutoff
    matches the user's own day, not the host's timezone.
    """
    before = request.args.get("before", "")
    if not before:
        from datetime import date as _d
        before = _d.today().isoformat()
    return jsonify(get_overdue_daily(before))

@main.route("/daily/stats", methods=["GET"])
def daily_stats():
    date = request.args.get("date")
    if not date:
        return jsonify({"error": "date required"}), 400
    return jsonify(get_daily_stats(date))

@main.route("/daily/categories", methods=["GET"])
def categories_list():
    cats = load_categories()
    return jsonify([{"id": c.id, "name": c.name, "color": c.color, "position": c.position} for c in cats])

@main.route("/daily/month-dots", methods=["GET"])
def daily_month_dots():
    year  = request.args.get("year",  type=int)
    month = request.args.get("month", type=int)
    if not year or not month:
        return jsonify({"error": "year and month required"}), 400
    return jsonify(get_month_dots(year, month))

@main.route("/daily/categories", methods=["POST"])
def categories_add():
    data = request.get_json()
    name = (data.get("name") or "").strip()
    color = data.get("color", "#06b6d4")
    if not name:
        return jsonify({"success": False, "error": "name required"}), 400
    cat = add_category(name, color)
    return jsonify({"success": True, "id": cat.id, "name": cat.name, "color": cat.color, "position": cat.position})

@main.route("/daily/categories/<int:id>/edit", methods=["POST"])
def categories_edit(id):
    data = request.get_json()
    update_category(id, name=data.get("name"), color=data.get("color"))
    return jsonify({"success": True})

@main.route("/daily/categories/<int:id>/delete", methods=["POST"])
def categories_delete(id):
    delete_category(id)
    return jsonify({"success": True})


@main.route("/daily/weekly-stats", methods=["GET"])
def daily_weekly_stats():
    date = request.args.get("date")
    if not date:
        return jsonify({"error": "date required"}), 400
    return jsonify(get_weekly_stats(date))

@main.route("/daily/analysis", methods=["GET"])
def daily_analysis():
    from_date = request.args.get("from")
    to_date   = request.args.get("to")
    category  = request.args.get("category") or None
    if not from_date or not to_date:
        return jsonify({"error": "from and to required"}), 400
    return jsonify(get_analysis(from_date, to_date, category=category))