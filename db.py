import os
from datetime import date, datetime, timedelta

from flask import has_app_context
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.exc import OperationalError

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = f"sqlite:///{os.path.join(BASE_DIR, 'app.db')}"

db = SQLAlchemy()


class Message(db.Model):
    __tablename__ = "messages"

    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.String, nullable=False)


class Todo(db.Model):
    __tablename__ = "todos"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String, nullable=False)
    details = db.Column(db.Text, nullable=True)
    due_date = db.Column(db.Date, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    completed = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class Article(db.Model):
    __tablename__ = "articles"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


def ensure_schema():
    if not has_app_context():
        raise RuntimeError("Database schema setup requires an application context")

    db.create_all()
    inspector = db.inspect(db.engine)
    if not inspector.has_table("todos"):
        db.create_all()
    if not inspector.has_table("articles"):
        db.create_all()
    if not inspector.has_table("messages"):
        db.create_all()


def init_db():
    ensure_schema()
    inspector = db.inspect(db.engine)
    if inspector.has_table("todos"):
        columns = {col["name"] for col in inspector.get_columns("todos")}
        required = {"id", "title", "details", "due_date", "completed", "created_at", "completed_at"}
        if not required.issubset(columns):
            # clear DB to migrate schema (acceptable per project constraints)
            db.drop_all()
            db.create_all()

    if inspector.has_table("messages") and db.session.query(Message).count() == 0:
        db.session.add(Message(text="Hello from SQLite"))
        db.session.commit()


def get_pending_todos():
    ensure_schema()
    try:
        return Todo.query.filter_by(completed=False).order_by(Todo.due_date.asc().nulls_last(), Todo.id.desc()).all()
    except OperationalError:
        db.session.rollback()
        ensure_schema()
        return Todo.query.filter_by(completed=False).order_by(Todo.due_date.asc().nulls_last(), Todo.id.desc()).all()


def get_completed_counts_by_day(days=30):
    """Return a chart payload with completed todo counts and article counts for the past `days` days."""
    end = date.today()
    start = end - timedelta(days=days - 1)

    from sqlalchemy import func

    todo_rows = (
        db.session.query(func.date(Todo.completed_at).label("d"), func.count(Todo.id))
        .filter(Todo.completed == True, Todo.completed_at != None, func.date(Todo.completed_at) >= start.isoformat())
        .group_by(func.date(Todo.completed_at))
        .order_by(func.date(Todo.completed_at))
        .all()
    )
    article_rows = (
        db.session.query(func.date(Article.created_at).label("d"), func.count(Article.id))
        .filter(func.date(Article.created_at) >= start.isoformat())
        .group_by(func.date(Article.created_at))
        .order_by(func.date(Article.created_at))
        .all()
    )

    todo_map = {r[0]: r[1] for r in todo_rows}
    article_map = {r[0]: r[1] for r in article_rows}

    results = []
    for i in range(days):
        current = start + timedelta(days=i)
        key = current.isoformat()
        results.append({
            "date": key,
            "completed_count": int(todo_map.get(key, 0)),
            "article_count": int(article_map.get(key, 0)),
        })
    return results


def add_todo(title, details=None, due_date=None):
    todo = Todo(title=title, details=details or None, due_date=due_date)
    db.session.add(todo)
    db.session.commit()


def complete_todo(todo_id):
    todo = Todo.query.get(todo_id)
    if todo:
        todo.completed = True
        todo.completed_at = datetime.utcnow()
        db.session.commit()


def add_article(title, body):
    article = Article(title=title, body=body)
    db.session.add(article)
    db.session.commit()
    return article


def get_articles():
    return Article.query.order_by(Article.created_at.desc(), Article.id.desc()).all()


def get_recent_articles(limit=3):
    return Article.query.order_by(Article.created_at.desc(), Article.id.desc()).limit(limit).all()


def get_article(article_id):
    return Article.query.get(article_id)


def init_app(app):
    app.config["SQLALCHEMY_DATABASE_URI"] = DB_PATH
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    db.init_app(app)
    with app.app_context():
        init_db()
