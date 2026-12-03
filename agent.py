"""Агент сбора системных сведений для локальной сети."""

import argparse
import hmac
import json
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from collector import collect_report
from protocol import ENDPOINT, PORT, TIMEOUT, local_address


class AgentServer(ThreadingHTTPServer):
    def __init__(self, address: tuple[str, int], code: str):
        self.authorization = f"Bearer {code}".encode("ascii")
        super().__init__(address, InventoryHandler)


class InventoryHandler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(TIMEOUT)
        super().setup()

    def do_GET(self):
        if self.path != ENDPOINT:
            self.send_report(404, {"error": "Такого запроса нет."})
            return
        authorization = self.headers.get("Authorization", "").encode("latin-1")
        if not hmac.compare_digest(authorization, self.server.authorization):
            self.send_report(401, {"error": "Неверный код доступа."})
            return
        try:
            data = collect_report()
        except OSError:
            self.send_report(500, {"error": "Ошибка чтения системных сведений."})
            return
        self.send_report(200, data)

    def send_report(self, status: int, data: dict):
        payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", type=local_address, default="127.0.0.1",
                        help="IPv4-адрес компьютера с агентом")
    args = parser.parse_args()
    code = secrets.token_urlsafe(12)
    try:
        with AgentServer((args.host, PORT), code) as server:
            print(f"Агент запущен на {args.host}:{PORT}", flush=True)
            print(f"Код доступа: {code}", flush=True)
            print("Для остановки нажмите Ctrl+C.", flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        print("\nАгент остановлен.")
    except OSError as exc:
        parser.exit(1, f"Не удалось запустить агент на {args.host}:{PORT}: {exc}\n")


if __name__ == "__main__":
    main()
