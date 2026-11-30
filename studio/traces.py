"""Transport validation for the viewer. It does not calculate ML features."""

import math
from dataclasses import dataclass

MAX_POINTS = 50_000
MAX_CLICKS = 10_000
MAX_COORDINATE = 1_000_000
MAX_TIME = 10**13


@dataclass(frozen=True)
class Trace:
    title: str
    source: str
    points: tuple
    clicks: tuple = ()
    unit: str = "kaynak birimi"
    click_counts: tuple | None = None
    ticks_per_second: float | None = None
    window_ms: int | None = None
    label: str | None = None

    def component_data(self):
        return dict(
            title=self.title,
            source=self.source,
            points=self.points,
            clicks=self.clicks,
            unit=self.unit,
            clickCounts=self.click_counts,
            ticksPerSecond=self.ticks_per_second,
            windowMs=self.window_ms,
            label=self.label,
        )


def _validated_events(items, *, limit, click=False):
    if not isinstance(items, (list, tuple)) or len(items) > limit:
        raise ValueError("Olay dizisi geçersiz veya boyut sınırını aşıyor.")
    result = []
    previous_time = 0
    for item in items:
        if not isinstance(item, (list, tuple)) or len(item) != (4 if click else 3):
            raise ValueError("Olay alanları eksik veya geçersiz.")
        x, y, timestamp = item[:3]
        if not all(
            type(value) in (int, float) and abs(value) <= bound and math.isfinite(value)
            for value, bound in zip(
                (x, y, timestamp), (MAX_COORDINATE, MAX_COORDINATE, MAX_TIME)
            )
        ):
            raise ValueError("Olay koordinatı veya zaman damgası geçersiz.")
        if timestamp < previous_time:
            raise ValueError("Zaman damgaları azalmayan sırada olmalı.")
        previous_time = timestamp
        if click and item[3] not in ("left", "right", "middle"):
            raise ValueError("Fare düğmesi tanınmıyor.")
        result.append(tuple(item))
    return tuple(result)


def make_trace(
    title,
    source,
    points,
    clicks=(),
    *,
    unit="kaynak birimi",
    click_counts=None,
    ticks_per_second=None,
    window_ms=None,
    label=None,
):
    return Trace(
        title,
        source,
        _validated_events(points, limit=MAX_POINTS),
        _validated_events(clicks, limit=MAX_CLICKS, click=True),
        unit,
        click_counts,
        ticks_per_second,
        window_ms,
        label,
    )


def read_browser_recording(payload, source):
    if not isinstance(payload, dict) or payload.get("schema") != 1:
        raise ValueError("Kayıt şeması desteklenmiyor.")
    points = payload.get("points")
    clicks = payload.get("clicks")
    title = {"live": "Canlı kayıt", "lab": "Bot Lab · Sentetik kayıt"}[source]
    trace = make_trace(title, source, points, clicks, unit="ms", ticks_per_second=1000)
    if not (trace.points or trace.clicks):
        raise ValueError("Kayıtta görüntülenecek bir olay yok.")
    return trace
