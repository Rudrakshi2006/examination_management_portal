from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))


def now_ist():
    return datetime.now(IST).replace(tzinfo=None).isoformat(timespec='minutes')


def parse_ist(value):
    """Read an HTML datetime-local value as an IST wall time."""
    return datetime.strptime(value, '%Y-%m-%dT%H:%M')
