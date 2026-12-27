# todo_app/main.py
import os
from datetime import datetime
from flask import Flask, abort, jsonify, redirect, render_template, request, url_for
from markdown import markdown

from db import db_manager

app = Flask(__name__)
HOST = os.getenv("FLASK_RUN_HOST", "127.0.0.1")
PORT = int(os.getenv("FLASK_RUN_PORT", "8000"))

db_manager.init_app(app)


def _parse_due_date(raw_value: str | None):
    """YYYY-MM-DD 形式の文字列を date に変換する。空文字や不正な形式の場合は None を返す。"""
    value = (raw_value or "").strip()
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None


def _parse_todo_options(form, default_progress: int = 0) -> tuple[str, int, int | None]:
    """フォーム入力からステータス・進捗・優先度を検証して返す。"""
    status = form.get("status", "not_started").strip() or "not_started"
    if status not in {"not_started", "in_progress", "blocked", "done"}:
        status = "not_started"

    try:
        progress = int(form.get("progress", default_progress))
    except ValueError:
        progress = default_progress

    priority_raw = form.get("priority", "").strip()
    priority = None
    if priority_raw:
        try:
            p = int(priority_raw)
            if 1 <= p <= 5:
                priority = p
        except ValueError:
            priority = None

    return status, progress, priority


def _group_todos_by_status(todos) -> dict[str, list]:
    """Todo 一覧をステータス（not_started / in_progress / blocked）ごとの辞書に振り分ける。"""
    grouped = {
        "not_started": [],
        "in_progress": [],
        "blocked": [],
    }
    for todo in todos:
        status = getattr(todo, "status", None) or "not_started"
        if status in grouped:
            grouped[status].append(todo)
        else:
            grouped["not_started"].append(todo)
    return grouped


@app.route("/")
def index():
    """トップ画面を表示する。Todo のステータス別件数と記事の総件数を渡す。"""
    activity = db_manager.get_index_summary()
    return render_template("index.html", activity=activity)


@app.route("/todos/list")
def todo_list_redirect():
    """旧 URL（/todos/list）から Todo 一覧ページ（/todos）へリダイレクトする。"""
    return redirect(url_for("todo_list"))


@app.route("/todos", methods=["GET", "POST"])
def todo_list():
    """Todo 一覧の表示と、POST による新規 Todo の登録を行う。"""
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        details = request.form.get("details", "").strip() or None
        due_date = _parse_due_date(request.form.get("due_date"))
        status, progress, priority = _parse_todo_options(request.form)

        if title:
            db_manager.add_todo(
                title,
                details=details,
                due_date=due_date,
                status=status,
                progress=progress,
                priority=priority,
            )
        return redirect(url_for("todo_list"))

    todos = db_manager.get_pending_todos()
    dashboard = db_manager.get_todo_dashboard_summary(days=30, include_all_completed=True)
    grouped_todos = _group_todos_by_status(todos)

    return render_template(
        "todo.html",
        todos=todos,
        grouped_todos=grouped_todos,
        status_summary=dashboard["summary"],
        status_rows=dashboard["status_rows"],
    )


@app.route("/todos/<int:todo_id>/status", methods=["POST"])
def update_todo_status_route(todo_id):
    """一覧画面から指定 ID の Todo のステータス・進捗・優先度を更新し、Todo 一覧ページへリダイレクトする。"""
    todo = db_manager.get_todo(todo_id)
    if todo is None:
        abort(404)

    status, progress, priority = _parse_todo_options(
        request.form,
        default_progress=todo.progress or 0,
    )
    db_manager.update_todo(
        todo_id,
        title=todo.title,
        details=todo.details,
        due_date=todo.due_date,
        status=status,
        progress=progress,
        priority=priority,
    )
    return redirect(url_for("todo_list"))


@app.route("/todos/<int:todo_id>/complete", methods=["POST"])
def complete_todo_route(todo_id):
    """指定 ID の Todo を完了状態に更新し、Todo 一覧ページへリダイレクトする。"""
    db_manager.complete_todo(todo_id)
    return redirect(url_for("todo_list"))


@app.route("/todos/<int:todo_id>/edit", methods=["GET", "POST"])
def edit_todo(todo_id):
    """指定 ID の Todo 編集画面を表示し、POST 送信時に入力値を検証して更新する。"""
    todo = db_manager.get_todo(todo_id)
    if todo is None:
        abort(404)

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        details = request.form.get("details", "").strip() or None
        due_date = _parse_due_date(request.form.get("due_date"))
        status, progress, priority = _parse_todo_options(
            request.form,
            default_progress=todo.progress or 0,
        )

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
            return redirect(url_for("todo_list"))

    return render_template("todo_edit.html", todo=todo)


@app.route("/articles")
def article_list():
    """記事一覧ページを表示する。"""
    articles = db_manager.get_articles()
    return render_template("article.html", articles=articles)


@app.route("/articles/new", methods=["GET", "POST"])
def article_new():
    """記事の新規作成画面を表示し、POST 送信時にタイトルと本文を保存して一覧へリダイレクトする。"""
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        body = request.form.get("body", "").strip()
        if title and body:
            db_manager.add_article(title, body)
            return redirect(url_for("article_list"))

    return render_template("article_new.html")


@app.route("/articles/<int:article_id>")
def article_detail(article_id):
    """指定 ID の記事詳細ページを表示する。本文は Markdown から HTML へ変換する。"""
    article = db_manager.get_article(article_id)
    if article is None:
        abort(404)
    article_body_html = markdown(article.body or "", extensions=["fenced_code", "tables", "nl2br"])
    return render_template("article_detail.html", article=article, article_body_html=article_body_html)


@app.route("/articles/<int:article_id>/edit")
def edit_article(article_id):
    """記事編集 URL から記事詳細ページへリダイレクトする。"""
    return redirect(url_for("article_detail", article_id=article_id))


@app.route("/api/completed_counts", methods=["GET"])
def completed_counts_api():
    """指定日数（クエリパラメータ days、既定 30）の日別完了 Todo 件数と記事投稿件数を JSON で返す。"""
    try:
        days = int(request.args.get("days", "30"))
    except ValueError:
        days = 30
    dashboard = db_manager.get_todo_dashboard_summary(days=days)
    return jsonify(dashboard["counts_by_day"])


if __name__ == "__main__":
    app.run(host=HOST, port=PORT, debug=True)