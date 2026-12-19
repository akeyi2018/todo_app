import os
from datetime import datetime
from flask import Flask, abort, jsonify, redirect, render_template, request, url_for
from markdown import markdown

from db import db_manager

app = Flask(__name__)
HOST = os.getenv("FLASK_RUN_HOST", "127.0.0.1")
PORT = int(os.getenv("FLASK_RUN_PORT", "8000"))

db_manager.init_app(app)


@app.route("/")
def index():
    todos = db_manager.get_pending_todos()
    recent_articles = db_manager.get_recent_articles(limit=3)
    counts_by_day = db_manager.get_completed_counts_by_day(days=30)
    completed_tasks = sum(row["completed_count"] for row in counts_by_day)

    activity = {
        "completed_tasks": completed_tasks,
        "not_started": len(todos),
        "in_progress": 0,
        "blocked": 0,
        "articles": len(recent_articles),
    }
    return render_template(
        "index.html",
        todos=todos,
        recent_articles=recent_articles,
        activity=activity,
    )


@app.route("/todos/list")
def todo_list_redirect():
    return redirect(url_for("todo_list"))


@app.route("/todos", methods=["GET", "POST"])
def todo_list():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        details = request.form.get("details", "").strip() or None
        due_date_value = request.form.get("due_date", "").strip() or None
        due_date = None
        if due_date_value:
            try:
                due_date = datetime.strptime(due_date_value, "%Y-%m-%d").date()
            except ValueError:
                due_date = None

        if title:
            db_manager.add_todo(title, details=details, due_date=due_date)
        return redirect(url_for("todo_list"))

    todos = db_manager.get_pending_todos()
    return render_template("todo.html", todos=todos)


@app.route("/todos/<int:todo_id>/complete", methods=["POST"])
def complete_todo_route(todo_id):
    db_manager.complete_todo(todo_id)
    return redirect(url_for("todo_list"))


@app.route("/todos/<int:todo_id>/edit", methods=["GET", "POST"])
def edit_todo(todo_id):
    todo = db_manager.get_todo(todo_id)
    if todo is None:
        abort(404)

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        details = request.form.get("details", "").strip() or None

        due_date_value = request.form.get("due_date", "").strip() or None
        due_date = None
        if due_date_value:
            try:
                due_date = datetime.strptime(due_date_value, "%Y-%m-%d").date()
            except ValueError:
                due_date = None

        status = request.form.get("status", "not_started").strip() or "not_started"
        if status not in {"not_started", "in_progress", "blocked", "done"}:
            status = "not_started"

        try:
            progress = int(request.form.get("progress", todo.progress or 0))
        except ValueError:
            progress = todo.progress or 0

        priority_raw = request.form.get("priority", "").strip()
        priority = None
        if priority_raw:
            try:
                p = int(priority_raw)
                if 1 <= p <= 5:
                    priority = p
            except ValueError:
                priority = None

        if title:
            db_manager.update_todo(
                todo_id,
                title=title,
                details=details,
                due_date=due_date,
                status=status,
                progress=progress,
                priority=priority,
            )
            return redirect(url_for("index"))

    return render_template("todo_edit.html", todo=todo)


@app.route("/articles")
def article_list():
    articles = db_manager.get_articles()
    return render_template("article.html", articles=articles)


@app.route("/articles/new", methods=["GET", "POST"])
def article_new():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        body = request.form.get("body", "").strip()
        if title and body:
            db_manager.add_article(title, body)
            return redirect(url_for("article_list"))

    return render_template("article_new.html")


@app.route("/articles/<int:article_id>")
def article_detail(article_id):
    article = db_manager.get_article(article_id)
    if article is None:
        abort(404)
    article_body_html = markdown(article.body or "", extensions=["fenced_code", "tables", "nl2br"])
    return render_template("article_detail.html", article=article, article_body_html=article_body_html)


@app.route("/articles/<int:article_id>/edit")
def edit_article(article_id):
    return redirect(url_for("article_detail", article_id=article_id))


@app.route("/api/completed_counts", methods=["GET"])
def completed_counts_api():
    try:
        days = int(request.args.get("days", "30"))
    except ValueError:
        days = 30
    data = db_manager.get_completed_counts_by_day(days=days)
    return jsonify(data)


if __name__ == "__main__":
    app.run(host=HOST, port=PORT, debug=True)