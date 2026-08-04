from flask import Flask
from db import init_app, get_pending_todos

app = Flask(__name__)
init_app(app)

with app.app_context():
    print(get_pending_todos())
