import http.client
import json
import socket
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from agent import AgentServer
from client import ReportError, fetch_report, report_rows, save_report


class InventoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.code = "test-code-known-to-agent"
        cls.server = AgentServer(("127.0.0.1", 0), cls.code)
        cls.port = cls.server.server_port
        cls.worker = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.worker.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.worker.join()

    def test_receives_system_information(self):
        report = fetch_report("127.0.0.1", self.code, self.port)
        self.assertTrue(report["os"])
        self.assertGreater(report["memory"]["total_bytes"], 0)
        self.assertTrue(any(label == "Процессор" for label, _ in report_rows(report)))

    def test_rejects_wrong_code(self):
        with self.assertRaisesRegex(ReportError, "отклонил код"):
            fetch_report("127.0.0.1", "wrong-code", self.port)

    def test_rejects_unrecognized_endpoint(self):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            connection.request("GET", "/")
            with connection.getresponse() as response:
                self.assertEqual(response.status, 404)
        finally:
            connection.close()

    def test_rejects_address_outside_local_network(self):
        with patch("client.http.client.HTTPConnection") as connect:
            with self.assertRaisesRegex(ReportError, "локальной сети"):
                fetch_report("8.8.8.8", self.code, self.port)
            connect.assert_not_called()

    def test_finishes_when_no_agent_listens(self):
        with socket.socket() as unused:
            unused.bind(("127.0.0.1", 0))
            port = unused.getsockname()[1]
        with self.assertRaisesRegex(ReportError, "подключиться|не ответил"):
            fetch_report("127.0.0.1", self.code, port)

    def test_saves_json_without_overwriting_existing_report(self):
        report = fetch_report("127.0.0.1", self.code, self.port)
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "report.json"
            save_report(report, target)
            self.assertEqual(json.loads(target.read_text(encoding="utf-8")), report)
            with self.assertRaisesRegex(ReportError, "уже существует"):
                save_report(report, target)
            self.assertEqual(json.loads(target.read_text(encoding="utf-8")), report)


if __name__ == "__main__":
    unittest.main()
