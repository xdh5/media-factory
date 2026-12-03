"""保存项目任务与 Codex 会话的对应关系。"""

import json
import sqlite3

class TaskJournal:
    def __init__(self, path):
        self.connection = sqlite3.connect(path)
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.execute("CREATE TABLE IF NOT EXISTS codex_tasks (task_id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
        self.connection.commit()

    def get(self, task_id):
        row = self.connection.execute("SELECT payload FROM codex_tasks WHERE task_id=?", (task_id,)).fetchone()
        return json.loads(row[0]) if row else None

    def save(self, task_id, payload):
        with self.connection:
            self.connection.execute("INSERT OR REPLACE INTO codex_tasks VALUES (?, ?)", (task_id, json.dumps(payload, ensure_ascii=False)))

    def close(self):
        self.connection.close()
