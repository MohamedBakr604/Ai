import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from devsync import api, db  # noqa: E402
from devsync.clock import clock  # noqa: E402
from devsync.seed import seed  # noqa: E402

# seeded ids
ADMIN, CLIENT_NILE, CLIENT_FINTECH = 1, 2, 3
OMAR_LEAD, SALMA_MEMBER, KARIM_LEFT, TAMER_SOLO_LEAD = 10, 11, 12, 13
NOUR, YOUSSEF, MARIAM, HANA, ALI_INCOMPLETE, DINA_OPTED_OUT, MOSTAFA_SUSPENDED, LAILA_PENDING = \
    14, 15, 16, 17, 18, 19, 21, 22
RANA_FULL_LEAD = 30
TEAM_PIXEL, TEAM_FULL, TEAM_SOLO = 1, 2, 3
SK = {n: i for i, n in enumerate(
    ["React", "TypeScript", "Node.js", "PostgreSQL", "Docker", "Python", "Django", "AWS", "Kubernetes",
     "Flutter", "Figma", "Vue.js", "Java", "Spring Boot", "GraphQL", "QA Automation"], start=1)}


class ApiTestCase(unittest.TestCase):
    def setUp(self):
        clock.reset()
        fd, self.path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        db.init(self.path)
        conn = db.connect(self.path)
        seed(conn)
        conn.close()

    def tearDown(self):
        os.remove(self.path)
        clock.reset()

    # -- tiny client
    def call(self, user, method, path, body=None, query=None):
        headers = {"X-User-Id": str(user)} if user else {}
        return api.handle(self.path, method, path, query or {}, headers, body and __import__("json").dumps(body))

    def q(self, sql, *args):
        conn = db.connect(self.path)
        try:
            return [dict(r) for r in conn.execute(sql, args)]
        finally:
            conn.close()

    def x(self, sql, *args):
        conn = db.connect(self.path)
        conn.execute(sql, args)
        conn.commit()
        conn.close()

    def assertError(self, resp, code, status=None):
        st, obj = resp
        self.assertIn("error", obj, resp)
        self.assertEqual(obj["error"]["code"], code, resp)
        if status:
            self.assertEqual(st, status)
        return obj["error"]["message"]
