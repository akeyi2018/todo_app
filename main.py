import os
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, jsonify, abort
from markdown import markdown

from db import (
    add_article,
    add_todo,
    complete_todo,
    get_article,
    get_articles,
    get_pending_todos,
    get_recent_articles,
    init_app,
)

app = Flask(__name__)
HOST = os.getenv("FLASK_RUN_HOST", "127.0.0.1")
PORT = int(os.getenv("FLASK_RUN_PORT", "8000"))


init_app(app)


@app.route("/")
def index():
    todos = get_pending_todos()
    recent_articles = get_recent_articles(limit=3)
    return render_template("index.html", todos=todos, recent_articles=recent_articles)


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
            add_todo(title, details=details, due_date=due_date)
        return redirect(url_for("todo_list"))

    todos = get_pending_todos()
    return render_template("todo.html", todos=todos)


@app.route("/todos/<int:todo_id>/complete", methods=["POST"])
def complete_todo_route(todo_id):
    complete_todo(todo_id)
    return redirect(url_for("todo_list"))


@app.route("/articles")
def article_list():
    articles = get_articles()
    return render_template("article.html", articles=articles)


@app.route("/articles/new", methods=["GET", "POST"])
def article_new():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        body = request.form.get("body", "").strip()
        if title and body:
            add_article(title, body)
            return redirect(url_for("article_list"))

    return render_template("article_new.html")


@app.route("/articles/<int:article_id>")
def article_detail(article_id):
    article = get_article(article_id)
    if article is None:
        abort(404)
    article_body_html = markdown(article.body or "", extensions=["fenced_code", "tables", "nl2br"])
    return render_template("article_detail.html", article=article, article_body_html=article_body_html)


@app.route('/api/completed_counts', methods=['GET'])
def completed_counts_api():
    try:
        days = int(request.args.get('days', '30'))
    except ValueError:
        days = 30
    from db import get_completed_counts_by_day
    data = get_completed_counts_by_day(days=days)
    return jsonify(data)


if __name__ == "__main__":
    app.run(host=HOST, port=PORT, debug=True)
