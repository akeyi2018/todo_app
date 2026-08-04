import pytest
from flask import Flask

from db import Article, add_article, db, get_recent_articles, init_app


@pytest.fixture
def app():
    test_app = Flask(__name__)
    test_app.config.update(
        TESTING=True,
        SQLALCHEMY_DATABASE_URI="sqlite:///:memory:",
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
    )
    init_app(test_app)

    with test_app.app_context():
        db.drop_all()
        db.create_all()
        yield test_app
        db.session.remove()
        db.drop_all()


def test_add_and_get_recent_articles(app):
    with app.app_context():
        add_article("First article", "Body 1")
        add_article("Second article", "Body 2")
        add_article("Third article", "Body 3")

        recent = get_recent_articles(limit=2)

    assert [article.title for article in recent] == ["Third article", "Second article"]
    assert Article.query.count() == 3
