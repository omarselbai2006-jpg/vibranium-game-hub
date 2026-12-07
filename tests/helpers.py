from datetime import UTC, datetime, timedelta

NEW_COMPUTER = {
    "label": "T-01",
    "zone_id": 1,
    "cpu": "Intel Core i5-12400F",
    "gpu": "RTX 3060",
    "ram_gb": 16,
    "monitor_hz": 165,
}


def slot(days=1, hour=12):
    """Болашақтағы 30 минутқа еселі уақыт."""
    base = datetime.now(UTC) + timedelta(days=days)
    return base.replace(hour=hour, minute=0, second=0, microsecond=0)


def booking(computer_id=1, days=1, hour=12, hours=2):
    return {
        "computer_id": computer_id,
        "start_at": slot(days, hour).isoformat(),
        "hours": hours,
    }
