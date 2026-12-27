# db.py (database management for todo_app)
import os
from datetime import date, datetime, timedelta, timezone

from flask import Flask, has_app_context
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func, inspect, text

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_FILE = os.path.join(BASE_DIR, "app.db")
DB_PATH = f"sqlite:///{DB_FILE}"

db = SQLAlchemy()


def _utc_now() -> datetime:
    """現在の UTC 日時を返す。"""
    return datetime.now(timezone.utc)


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
    created_at = db.Column(db.DateTime, nullable=False, default=_utc_now)


class Article(db.Model):
    __tablename__ = "articles"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=_utc_now)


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

    STATUS_LABELS = (
        ("completed_tasks", "完了タスク"),
        ("not_started", "未着手"),
        ("in_progress", "着手中"),
        ("blocked", "保留"),
    )

    def __init__(self, database: SQLAlchemy = db, db_path: str = DB_PATH, db_file: str = DB_FILE):
        """SQLAlchemy インスタンスと DB パス・ファイルパスを受け取って初期化する。"""
        self.db = database
        self.db_path = db_path
        self.db_file = db_file

    def is_db_initialized(self) -> bool:
        """DB ファイルの存在・サイズと、アプリコンテキスト内では必須テーブル・カラムの有無から初期化済みかを判定する。"""
        if not os.path.exists(self.db_file) or os.path.getsize(self.db_file) == 0:
            return False
        if not has_app_context():
            return True
        inspector = inspect(self.db.engine)
        required_tables = {"messages", "todos", "articles"}
        if not required_tables.issubset(set(inspector.get_table_names())):
            return False
        columns = {col["name"] for col in inspector.get_columns("todos")}
        return self.REQUIRED_TODO_COLUMNS.issubset(columns)

    def _ensure_todo_columns(self):
        """既存の todos テーブルに不足しているカラム（status, progress, priority）を追加する。"""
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
        """アプリコンテキスト内でテーブル作成と todos テーブルのカラム補完を実行する。"""
        if not has_app_context():
            raise RuntimeError("Database schema setup requires an application context")

        self.db.create_all()
        self._ensure_todo_columns()

    def init_db(self):
        """スキーマを整備（必須カラム不足時は再作成）し、messages テーブルが空なら初期データを投入する。"""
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
        """未完了の Todo を期限の昇順（未設定は末尾）・ID の降順で取得する。"""
        return (
            Todo.query.filter_by(completed=False)
            .order_by(Todo.due_date.asc().nulls_last(), Todo.id.desc())
            .all()
        )

    def _get_todo_status_summary(self) -> dict[str, int]:
        """Todo のステータス別件数（完了タスク/未着手/着手中/保留）を集計して辞書で返す。"""
        status_rows = (
            self.db.session.query(Todo.completed, Todo.status, func.count(Todo.id))
            .group_by(Todo.completed, Todo.status)
            .all()
        )
        summary = {
            "completed_tasks": 0,
            "not_started": 0,
            "in_progress": 0,
            "blocked": 0,
        }
        for completed, status, count in status_rows:
            cnt = int(count)
            if completed or status == "done":
                summary["completed_tasks"] += cnt
            elif status == "in_progress":
                summary["in_progress"] += cnt
            elif status == "blocked":
                summary["blocked"] += cnt
            else:
                summary["not_started"] += cnt
        return summary

    def get_index_summary(self) -> dict[str, int]:
        """トップ画面用に Todo のステータス別件数と記事の総件数を返す。"""
        summary = self._get_todo_status_summary()
        article_count = self.db.session.query(func.count(Article.id)).scalar() or 0
        return {
            **summary,
            "articles": int(article_count),
        }

    def _count_by_date(self, model, column, start_date: date, extra_filters=()) -> dict[str, int]:
        """指定モデル・日付カラムについて、開始日以降の日別件数を {YYYY-MM-DD: 件数} の辞書で返す。"""
        date_expr = func.date(column)
        rows = (
            self.db.session.query(date_expr.label("d"), func.count(model.id))
            .filter(date_expr >= start_date.isoformat(), *extra_filters)
            .group_by(date_expr)
            .order_by(date_expr)
            .all()
        )
        return {day: int(count) for day, count in rows if day is not None}

    def get_todo_dashboard_summary(self, days: int = 30, include_all_completed: bool = True) -> dict:
        """日別推移とステータス別件数（完了タスク/未着手/着手中/保留）をまとめて返す。"""
        end = date.today()
        start = end - timedelta(days=days - 1)

        todo_map = self._count_by_date(
            Todo,
            Todo.completed_at,
            start,
            extra_filters=(Todo.completed.is_(True), Todo.completed_at.is_not(None)),
        )
        article_map = self._count_by_date(Article, Article.created_at, start)

        counts_by_day = []
        for i in range(days):
            key = (start + timedelta(days=i)).isoformat()
            counts_by_day.append({
                "date": key,
                "completed_count": todo_map.get(key, 0),
                "article_count": article_map.get(key, 0),
            })

        summary = self._get_todo_status_summary()

        if not include_all_completed:
            summary["completed_tasks"] = sum(row["completed_count"] for row in counts_by_day)

        status_rows_table = [
            {"key": key, "label": label, "count": summary[key]}
            for key, label in self.STATUS_LABELS
        ]

        return {
            "counts_by_day": counts_by_day,
            "summary": summary,
            "status_rows": status_rows_table,
        }

    def get_completed_counts_by_day(self, days: int = 30):
        """過去 days 日分の完了 Todo 件数と記事投稿件数の日別リストを返す。"""
        return self.get_todo_dashboard_summary(days=days)["counts_by_day"]

    def _apply_todo_status_fields(self, todo: Todo, status: str, progress: int, priority):
        """Todo にステータス・進捗・優先度を反映し、完了判定に応じて completed と completed_at を更新する。"""
        todo.status = status or "not_started"
        todo.progress = max(0, min(100, int(progress)))
        todo.priority = priority

        is_done = todo.status == "done" or todo.progress >= 100
        if is_done:
            todo.status = "done"
            todo.progress = 100
            todo.completed = True
            if todo.completed_at is None:
                todo.completed_at = _utc_now()
        else:
            todo.completed = False
            todo.completed_at = None

    def add_todo(
        self,
        title,
        details=None,
        due_date=None,
        status="not_started",
        progress=0,
        priority=None,
    ):
        """新しい Todo を作成してデータベースへ保存する。完了判定時は完了日時も記録する。"""
        todo = Todo(title=title, details=details or None, due_date=due_date)
        self._apply_todo_status_fields(todo, status=status, progress=progress, priority=priority)
        self.db.session.add(todo)
        self.db.session.commit()

    def complete_todo(self, todo_id):
        """指定 ID の Todo を完了状態（status='done', progress=100）に更新し、完了日時を記録する。"""
        todo = self.db.session.get(Todo, todo_id)
        if todo:
            todo.status = "done"
            todo.progress = 100
            todo.completed = True
            todo.completed_at = _utc_now()
            self.db.session.commit()

    def add_article(self, title, body):
        """新しい記事を作成してデータベースへ保存し、作成した Article を返す。"""
        article = Article(title=title, body=body)
        self.db.session.add(article)
        self.db.session.commit()
        return article

    def get_articles(self):
        """すべての記事を作成日時の降順・ID の降順で取得する。"""
        return Article.query.order_by(Article.created_at.desc(), Article.id.desc()).all()

    def get_recent_articles(self, limit=3):
        """最新の記事を指定件数だけ作成日時の降順・ID の降順で取得する。"""
        return Article.query.order_by(Article.created_at.desc(), Article.id.desc()).limit(limit).all()

    def get_article(self, article_id):
        """指定 ID の記事を 1 件取得する。存在しない場合は None を返す。"""
        return self.db.session.get(Article, article_id)

    def get_todo(self, todo_id):
        """指定 ID の Todo を 1 件取得する。存在しない場合は None を返す。"""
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
        """指定 ID の Todo の各項目を更新して返す。完了判定時は完了日時も更新し、該当がなければ None を返す。"""
        todo = self.db.session.get(Todo, todo_id)
        if not todo:
            return None

        todo.title = title
        todo.details = details or None
        todo.due_date = due_date
        self._apply_todo_status_fields(todo, status=status, progress=progress, priority=priority)

        self.db.session.commit()
        return todo

    def init_app(self, app: Flask, initialize_db: bool = False):
        """Flask アプリへ SQLAlchemy 設定を適用する。デフォルトでは DB の初期化やスキーマ変更を行わない。"""
        app.config["SQLALCHEMY_DATABASE_URI"] = self.db_path
        app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
        if "sqlalchemy" not in app.extensions:
            self.db.init_app(app)

        if initialize_db:
            with app.app_context():
                self.init_db()


db_manager = DatabaseManager(db, DB_PATH, DB_FILE)


def create_app() -> Flask:
    """DatabaseManager を紐づけた Flask アプリインスタンスを生成して返す。"""
    app = Flask(__name__)
    db_manager.init_app(app)
    return app


def main():
    """DB の存在・必須テーブル・カラムを確認して必要に応じて初期化し、未完了 Todo 件数を出力する。"""
    app = create_app()
    with app.app_context():
        if not os.path.exists(db_manager.db_file) or os.path.getsize(db_manager.db_file) == 0:
            db_manager.init_db()
        else:
            inspector = inspect(db_manager.db.engine)
            required_tables = {"messages", "todos", "articles"}
            if not required_tables.issubset(set(inspector.get_table_names())):
                db_manager.init_db()
            else:
                db_manager.ensure_schema()
        print(f"DB ready: {db_manager.db_file}")
        print(f"Pending todos: {len(db_manager.get_pending_todos())}")


if __name__ == "__main__":
    main()