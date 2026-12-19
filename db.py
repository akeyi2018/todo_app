import os
from datetime import date, datetime, timedelta

from flask import Flask, has_app_context
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func, inspect, text
from sqlalchemy.exc import OperationalError

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_FILE = os.path.join(BASE_DIR, "app.db")
DB_PATH = f"sqlite:///{DB_FILE}"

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
    status = db.Column(db.String(20), nullable=False, default="not_started")
    progress = db.Column(db.Integer, nullable=False, default=0)
    priority = db.Column(db.Integer, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    completed = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class Article(db.Model):
    __tablename__ = "articles"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class DatabaseManager:
    """Flask-SQLAlchemy を用いたスキーマ管理および CRUD 操作をまとめるクラス。"""

    REQUIRED_TODO_COLUMNS = {
        "id",
        "title",
        "details",
        "due_date",
        "status",
        "progress",
        "priority",
        "completed",
        "created_at",
        "completed_at",
    }

    def __init__(self, database: SQLAlchemy = db, db_path: str = DB_PATH, db_file: str = DB_FILE):
        self.db = database
        self.db_path = db_path
        self.db_file = db_file

    def is_db_initialized(self) -> bool:
        if not os.path.exists(self.db_file) or os.path.getsize(self.db_file) == 0:
            return False
        if not has_app_context():
            return True
        inspector = inspect(self.db.engine)
        required_tables = {"messages", "todos", "articles"}
        return required_tables.issubset(set(inspector.get_table_names()))

    def _ensure_todo_columns(self):
        inspector = inspect(self.db.engine)
        if not inspector.has_table("todos"):
            return
        columns = {col["name"] for col in inspector.get_columns("todos")}
        with self.db.engine.begin() as conn:
            if "status" not in columns:
                conn.execute(
                    text("ALTER TABLE todos ADD COLUMN status VARCHAR(20) NOT NULL DEFAULT 'not_started'")
                )
            if "progress" not in columns:
                conn.execute(
                    text("ALTER TABLE todos ADD COLUMN progress INTEGER NOT NULL DEFAULT 0")
                )
            if "priority" not in columns:
                conn.execute(text("ALTER TABLE todos ADD COLUMN priority INTEGER"))

    def ensure_schema(self):
        if not has_app_context():
            raise RuntimeError("Database schema setup requires an application context")

        self.db.create_all()
        self._ensure_todo_columns()

    def init_db(self):
        self.ensure_schema()
        inspector = inspect(self.db.engine)
        if inspector.has_table("todos"):
            columns = {col["name"] for col in inspector.get_columns("todos")}
            if not self.REQUIRED_TODO_COLUMNS.issubset(columns):
                self._ensure_todo_columns()
                inspector = inspect(self.db.engine)
                columns = {col["name"] for col in inspector.get_columns("todos")}
                if not self.REQUIRED_TODO_COLUMNS.issubset(columns):
                    self.db.drop_all()
                    self.db.create_all()

        if inspector.has_table("messages") and self.db.session.query(Message).count() == 0:
            self.db.session.add(Message(text="Hello from SQLite"))
            self.db.session.commit()

    def get_pending_todos(self):
        self.ensure_schema()
        try:
            return (
                Todo.query.filter_by(completed=False)
                .order_by(Todo.due_date.asc().nulls_last(), Todo.id.desc())
                .all()
            )
        except OperationalError:
            self.db.session.rollback()
            self._ensure_todo_columns()
            return (
                Todo.query.filter_by(completed=False)
                .order_by(Todo.due_date.asc().nulls_last(), Todo.id.desc())
                .all()
            )

    def get_completed_counts_by_day(self, days=30):
        """Return a chart payload with completed todo counts and article counts for the past `days` days."""
        end = date.today()
        start = end - timedelta(days=days - 1)

        todo_rows = (
            self.db.session.query(func.date(Todo.completed_at).label("d"), func.count(Todo.id))
            .filter(
                Todo.completed == True,
                Todo.completed_at != None,
                func.date(Todo.completed_at) >= start.isoformat(),
            )
            .group_by(func.date(Todo.completed_at))
            .order_by(func.date(Todo.completed_at))
            .all()
        )
        article_rows = (
            self.db.session.query(func.date(Article.created_at).label("d"), func.count(Article.id))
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

    def add_todo(self, title, details=None, due_date=None):
        todo = Todo(title=title, details=details or None, due_date=due_date)
        self.db.session.add(todo)
        self.db.session.commit()

    def complete_todo(self, todo_id):
        todo = self.db.session.get(Todo, todo_id)
        if todo:
            todo.status = "done"
            todo.progress = 100
            todo.completed = True
            todo.completed_at = datetime.utcnow()
            self.db.session.commit()

    def add_article(self, title, body):
        article = Article(title=title, body=body)
        self.db.session.add(article)
        self.db.session.commit()
        return article

    def get_articles(self):
        return Article.query.order_by(Article.created_at.desc(), Article.id.desc()).all()

    def get_recent_articles(self, limit=3):
        return Article.query.order_by(Article.created_at.desc(), Article.id.desc()).limit(limit).all()

    def get_article(self, article_id):
        return self.db.session.get(Article, article_id)

    def get_todo(self, todo_id):
        return self.db.session.get(Todo, todo_id)

    def update_todo(
        self,
        todo_id,
        title,
        details=None,
        due_date=None,
        status="not_started",
        progress=0,
        priority=None,
    ):
        todo = self.db.session.get(Todo, todo_id)
        if not todo:
            return None

        todo.title = title
        todo.details = details or None
        todo.due_date = due_date
        todo.status = status or "not_started"
        todo.progress = max(0, min(100, int(progress)))
        todo.priority = priority

        is_done = todo.status == "done" or todo.progress >= 100
        if is_done:
            todo.status = "done"
            todo.progress = 100
            todo.completed = True
            if todo.completed_at is None:
                todo.completed_at = datetime.utcnow()
        else:
            todo.completed = False
            todo.completed_at = None

        self.db.session.commit()
        return todo

    def init_app(self, app: Flask, initialize_db: bool | None = None):
        app.config["SQLALCHEMY_DATABASE_URI"] = self.db_path
        app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
        if "sqlalchemy" not in app.extensions:
            self.db.init_app(app)

        if initialize_db is None:
            initialize_db = not os.path.exists(self.db_file) or os.path.getsize(self.db_file) == 0

        if initialize_db:
            with app.app_context():
                self.init_db()


db_manager = DatabaseManager(db, DB_PATH, DB_FILE)


def create_app() -> Flask:
    app = Flask(__name__)
    db_manager.init_app(app)
    return app


def main():
    app = create_app()
    with app.app_context():
        if not db_manager.is_db_initialized():
            db_manager.init_db()
        print(f"DB ready: {db_manager.db_file}")
        print(f"Pending todos: {len(db_manager.get_pending_todos())}")


if __name__ == "__main__":
    main()