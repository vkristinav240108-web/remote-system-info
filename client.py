"""Получение и сохранение системных сведений."""

import http.client
import json
from pathlib import Path

from protocol import ENDPOINT, MAX_REPORT_BYTES, PORT, REPORT_VERSION, TIMEOUT, local_address


class ReportError(Exception):
    """Ошибка, которую можно показать в окне приложения."""


def fetch_report(address: str, code: str, port: int = PORT) -> dict:
    try:
        host = local_address(address)
    except ValueError as exc:
        raise ReportError(str(exc)) from exc

    code = code.strip()
    if not code or not all(c.isascii() and (c.isalnum() or c in "-_") for c in code):
        raise ReportError("Введите код, который показал агент.")

    connection = http.client.HTTPConnection(host, port, timeout=TIMEOUT)
    try:
        connection.request("GET", ENDPOINT, headers={"Authorization": f"Bearer {code}"})
        with connection.getresponse() as response:
            if response.status == 401:
                raise ReportError("Агент отклонил код доступа.")
            if response.status != 200:
                raise ReportError(f"Агент ответил с ошибкой HTTP {response.status}.")
            body = response.read(MAX_REPORT_BYTES + 1)
    except TimeoutError as exc:
        raise ReportError("Агент не ответил за 5 секунд.") from exc
    except (OSError, http.client.HTTPException) as exc:
        raise ReportError("Не удалось подключиться. Проверьте адрес и запущен ли агент.") from exc
    finally:
        connection.close()

    if len(body) > MAX_REPORT_BYTES:
        raise ReportError("Ответ агента слишком большой.")
    try:
        report = json.loads(body)
        if not isinstance(report, dict) or report.get("version") != REPORT_VERSION:
            raise ValueError
        report_rows(report)
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise ReportError("Агент вернул сведения в неизвестном формате.") from exc
    return report


def gib(value: int) -> str:
    return f"{value / (1024 ** 3):.1f} ГиБ"


def report_rows(report: dict) -> list[tuple[str, str]]:
    cpu, memory = report["cpu"], report["memory"]
    rows = [
        ("Компьютер", str(report["hostname"])),
        ("Операционная система", str(report["os"])),
        ("Архитектура", str(report["architecture"])),
        ("Процессор", str(cpu["model"])),
        ("Логические процессоры", str(cpu["threads"] or "—")),
        ("Загрузка процессора", f'{cpu["load_percent"]:.1f} %'),
        ("Оперативная память", gib(memory["total_bytes"])),
        ("Доступно памяти", gib(memory["available_bytes"])),
        ("Загрузка памяти", f'{memory["load_percent"]:.1f} %'),
        ("Время сбора (UTC)", str(report["collected_at"])),
    ]
    for disk in report["disks"]:
        rows.append((f'Диск {disk["mount"]}', f'Свободно {gib(disk["free_bytes"])} из {gib(disk["total_bytes"])}'))
    return rows


def save_report(report: dict, path: Path):
    try:
        text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
        with path.open("x", encoding="utf-8") as file:
            file.write(text)
    except FileExistsError as exc:
        raise ReportError("Файл уже существует. Выберите другое имя.") from exc
    except OSError as exc:
        raise ReportError("Не удалось сохранить файл.") from exc
