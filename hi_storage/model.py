from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from typing import Protocol


@dataclass(frozen=True)
class Usage:
    total: int | None
    used: int
    available: int | None
    drive: int | None = None
    trash: int | None = None

    def __post_init__(self):
        for value in (self.total, self.used, self.available, self.drive, self.trash):
            if value is not None and (type(value) is not int or value < 0):
                raise ValueError("Medición inválida")

    @property
    def percent(self):
        return 100 * self.used / self.total if self.total else None


@dataclass(frozen=True)
class Sample:
    key: str
    status: str
    usage: Usage | None = None
    filesystem: str = ""
    medium: str = ""
    external: bool = False
    last_success: datetime | None = None
    # Identidad interna de montaje. No se exporta ni persiste.
    identity: str = field(default="", repr=False)
    model: str = ""
    physical: int | None = None
    hidden: bool = False
    encrypted: bool = False
    mounted: bool = False
    name: str = ""

    def stale(self, now, interval):
        return (self.status != "ok" or self.last_success is None or
                (now - self.last_success).total_seconds() > 2 * interval)

    def color(self, thresholds=(70, 85, 95)):
        percent = self.usage.percent if self.usage else None
        if self.status != "ok" or percent is None:
            return "gris"
        return ("verde", "amarillo", "naranja", "rojo")[sum(
            percent >= threshold for threshold in thresholds)]


class Provider(Protocol):
    interval: int

    def read(self) -> list[Sample]: ...


class Monitor:
    """Una instancia por proveedor o cuenta. Caché limitada al inventario actual."""

    def __init__(self, provider: Provider):
        self.provider = provider
        self.cache = {}

    def refresh(self):
        try:
            rows = self.provider.read()
        except OSError:
            if not self.cache:
                raise
            rows = [replace(s, status="error") for s in self.cache.values()]
        now = datetime.now(timezone.utc)
        current = {}
        for row in rows:
            old = self.cache.get(row.key)
            if row.status == "ok" and row.usage is not None:
                row = replace(row, last_success=now)
            elif old and old.identity == row.identity:
                row = replace(row, usage=old.usage, last_success=old.last_success)
            current[row.key] = row
        self.cache = current
        return list(current.values())
