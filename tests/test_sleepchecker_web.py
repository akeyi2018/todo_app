import os
import csv
import tempfile
from flask import url_for


def test_sleep_checker_web_app(tmp_path, monkeypatch):
    # Import module after ensuring Flask is available
    from AlarmClock.SleepCheckerForWeb import create_app

    log_path = tmp_path / 'sleep_log.csv'
    app = create_app(log_path=str(log_path))
    app.testing = True

    with app.test_client() as client:
        response = client.get('/')
        assert response.status_code == 200
        assert '入眠' in response.get_data(as_text=True)
        assert '起床' in response.get_data(as_text=True)

        # Post sleep event
        response = client.post('/sleep', follow_redirects=True)
        assert response.status_code == 200

        # Post wake event
        response = client.post('/wake', follow_redirects=True)
        assert response.status_code == 200

    with open(log_path, newline='', encoding='utf-8') as f:
        rows = list(csv.reader(f))

    assert len(rows) == 2
    assert rows[0][1] == '入眠'
    assert rows[1][1] == '起床'
