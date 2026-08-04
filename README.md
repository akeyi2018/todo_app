# Flask Todo & Article Dashboard

このプロジェクトは、Flask を使って構築したシンプルなタスク管理・記事投稿ダッシュボードです。Todo の登録、完了、期限管理に加えて、記事の投稿・一覧表示・詳細閲覧を行えます。

## 主な機能

- Todo の作成・完了・期限管理
- 記事の投稿・一覧表示・詳細閲覧
- ダッシュボードで最新記事と未完了タスクを確認
- 直近の活動をグラフで可視化
- Bootstrap ベースの見た目で操作しやすい UI

## 技術スタック

- Python
- Flask
- Flask-SQLAlchemy
- SQLite
- Bootstrap
- Chart.js

## 実行方法

```bash
python main.py
```

ブラウザで次の URL にアクセスしてください。

- http://127.0.0.1:8000/
- http://127.0.0.1:8000/todos
- http://127.0.0.1:8000/articles

## プロジェクト構成

- main.py: アプリケーションのルーティングと画面制御
- db.py: データベースモデルと処理ロジック
- templates/: Flask テンプレート群
- tests/: 主要機能のテスト
