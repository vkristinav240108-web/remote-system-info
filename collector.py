"""Сбор сведений на компьютере, где запущен агент."""

import platform
from datetime import datetime, timezone

import psutil

from protocol import REPORT_VERSION


def collect_disks() -> list[dict]:
    disks = []
    for partition in psutil.disk_partitions():
        if "remote" in partition.opts.split(","):
            continue
        try:
            usage = psutil.disk_usage(partition.mountpoint)
        except OSError:
            continue
        disks.append({
            "mount": partition.mountpoint,
            "filesystem": partition.fstype,
            "total_bytes": usage.total,
            "free_bytes": usage.free,
        })
    return disks


def collect_report() -> dict:
    version = platform.win32_ver()[1] or platform.mac_ver()[0] or platform.release()
    memory = psutil.virtual_memory()
    return {
        "version": REPORT_VERSION,
        "hostname": platform.node(),
        "collected_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "os": f"{platform.system()} {version}",
        "architecture": platform.machine(),
        "cpu": {
            "model": platform.processor() or platform.machine(),
            "threads": psutil.cpu_count(),
            "load_percent": psutil.cpu_percent(interval=0.2),
        },
        "memory": {
            "total_bytes": memory.total,
            "available_bytes": memory.available,
            "load_percent": memory.percent,
        },
        "disks": collect_disks(),
    }
