"""Exercise the task data layer without touching the user's tasks.db."""
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from server import Problem, execute, validate


class TaskTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        init = Path(__file__).resolve().with_name("database.py")
        subprocess.run([sys.executable, str(init)], cwd=directory.name, check=True,
                       stdout=subprocess.DEVNULL)
        self.db = sqlite3.connect(Path(directory.name) / "tasks.db")
        self.addCleanup(self.db.close)
        self.db.row_factory = sqlite3.Row

    def test_task_lifecycle(self):
        data = validate({"title": "  გამოცდა  ", "priority": "high", "due_date": "2030-05-01"})
        status, item = execute(self.db, "POST", None, data)
        self.assertEqual(status, 201)
        self.assertEqual(item["title"], "გამოცდა")
        self.assertIs(item["completed"], False)
        key = item["id"]
        _, updated = execute(self.db, "PUT", key, validate({"completed": True}))
        self.assertIs(updated["completed"], True)
        self.assertEqual(updated["priority"], "high")
        self.assertEqual(execute(self.db, "GET", None, None)[1], [updated])
        execute(self.db, "DELETE", key, None)
        self.assertEqual(execute(self.db, "GET", None, None)[1], [])

    def test_validation(self):
        for data in ({"title": " "}, {"priority": "urgent"}, {"due_date": "2030-02-30"},
                     {"completed": "false"}, {"unknown": 1}):
            with self.subTest(data=data), self.assertRaises(Problem) as caught:
                validate(data)
            self.assertEqual(caught.exception.status, 400)

    def test_missing_task(self):
        with self.assertRaises(Problem) as caught:
            execute(self.db, "DELETE", 999, None)
        self.assertEqual(caught.exception.status, 404)


if __name__ == "__main__":
    unittest.main()
