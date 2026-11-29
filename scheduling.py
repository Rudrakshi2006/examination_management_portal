from datetime import datetime, timedelta, timezone

from db import get_db

IST = timezone(timedelta(hours=5, minutes=30))
SLOT_EXAMINER_FIELDS = (
    'slots.*, users.name AS examiner_name, users.role AS examiner_role, users.status AS examiner_status'
)


def now_ist():
    return datetime.now(IST).replace(tzinfo=None).isoformat(timespec='minutes')


def parse_ist(value):
    """Read an HTML datetime-local value as an IST wall time."""
    return datetime.strptime(value, '%Y-%m-%dT%H:%M')


def get_slot(slot_id):
    return get_db().execute(
        f'SELECT {SLOT_EXAMINER_FIELDS} '
        'FROM slots JOIN users ON users.id = slots.examiner_id WHERE slots.id = ?', (slot_id,),
    ).fetchone()


def slots_with_occupancy(exam_id):
    return get_db().execute(
        f'SELECT {SLOT_EXAMINER_FIELDS}, '
        "(SELECT count(*) FROM bookings WHERE slot_id = slots.id AND status IN ('Booked', 'Completed')) AS occupied "
        'FROM slots JOIN users ON users.id = slots.examiner_id WHERE slots.exam_id = ? ORDER BY slots.start_at, slots.id',
        (exam_id,),
    ).fetchall()


def occupied_seats(slot_id):
    return get_db().execute(
        "SELECT count(*) FROM bookings WHERE slot_id = ? AND status IN ('Booked', 'Completed')", (slot_id,),
    ).fetchone()[0]


def slot_is_eligible(slot, exam, now):
    return (slot['status'] == 'Scheduled' and slot['examiner_role'] == 'Examiner'
            and slot['examiner_status'] == 'Approved' and slot['start_at'] >= exam['booking_end']
            and slot['start_at'] > now)


def slot_overlaps(examiner_id, start_at, end_at, *, ignore_slot_id=None):
    # Strict comparisons allow one slot to start exactly when another ends.
    return get_db().execute(
        "SELECT 1 FROM slots WHERE examiner_id = ? AND status = 'Scheduled' "
        'AND start_at < ? AND end_at > ? AND id != ? LIMIT 1',
        (examiner_id, end_at, start_at, ignore_slot_id or 0),
    ).fetchone() is not None
