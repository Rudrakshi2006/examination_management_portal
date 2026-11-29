import sqlite3
from datetime import timedelta

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from auth import role_required
from db import get_db
from scheduling import now_ist, parse_ist

bp = Blueprint('examiner', __name__, url_prefix='/examiner')


@bp.get('/dashboard')
@role_required('Examiner', ('Approved',))
def dashboard():
    exams = get_db().execute(
        'SELECT exams.*, courses.code AS course_code FROM examiner_assignments '
        'JOIN exams ON exams.id = examiner_assignments.exam_id '
        'JOIN courses ON courses.id = exams.course_id WHERE examiner_id = ? '
        'ORDER BY exams.archived, exams.id DESC', (g.user['id'],),
    ).fetchall()
    now = now_ist()
    creatable = {exam['id'] for exam in exams if slot_creation_open(exam, now)}
    return render_template('examiner/dashboard.html', exams=exams, creatable=creatable)


@bp.get('/pending')
@role_required('Examiner', ('Pending',))
def pending():
    return render_template('examiner/pending.html')


def slot_creation_open(exam, now):
    return (not exam['archived'] and exam['phase'] == 'Slot Creation'
            and exam['creation_start'] <= now < exam['creation_end'])


def slot_changes_open(slot, now):
    return not slot['archived'] and slot['status'] == 'Scheduled' and now < slot['booking_start']


def get_assigned_exam(exam_id):
    if not 0 < exam_id <= 9223372036854775807:
        abort(404, description='Assigned exam not found.')
    exam = get_db().execute(
        'SELECT exams.* FROM exams JOIN examiner_assignments ON exam_id = exams.id '
        'WHERE exams.id = ? AND examiner_id = ?', (exam_id, g.user['id']),
    ).fetchone()
    if exam is None:
        abort(404, description='Assigned exam not found.')
    return exam


def get_owned_slot(slot_id):
    if not 0 < slot_id <= 9223372036854775807:
        abort(404, description='Slot not found.')
    slot = get_db().execute(
        'SELECT slots.*, exams.name AS exam_name, exams.archived, exams.booking_start '
        'FROM slots JOIN exams ON exams.id = slots.exam_id '
        'WHERE slots.id = ? AND examiner_id = ?', (slot_id, g.user['id']),
    ).fetchone()
    if slot is None:
        abort(404, description='Slot not found.')
    return slot


@bp.get('/slots')
@role_required('Examiner', ('Approved',))
def my_slots():
    slots = get_db().execute(
        'SELECT slots.*, exams.name AS exam_name, exams.archived, exams.booking_start '
        'FROM slots JOIN exams ON exams.id = slots.exam_id WHERE examiner_id = ? '
        'ORDER BY start_at, slots.id', (g.user['id'],),
    ).fetchall()
    now = now_ist()
    editable = {slot['id'] for slot in slots if slot_changes_open(slot, now)}
    return render_template('examiner/slots.html', slots=slots, editable=editable)


def validate_slot(values, exam, slot_id):
    errors = []
    start_at = end_at = capacity = None
    try:
        capacity = int(values.get('capacity', ''))
        if not 1 <= capacity <= 10000:
            raise ValueError
    except ValueError:
        errors.append('Capacity must be a whole number from 1 to 10000.')
    try:
        start = parse_ist(values.get('start_at', '').strip())
        end_input = values.get('end_at', '').strip()
        end = parse_ist(end_input) if end_input else start + timedelta(minutes=exam['duration_minutes'])
        start_at = start.isoformat(timespec='minutes')
        end_at = end.isoformat(timespec='minutes')
    except (ValueError, OverflowError):
        errors.append('Enter valid IST times. Leave the end blank to use the exam duration.')

    if not errors:
        if start_at >= end_at:
            errors.append('Slot end must be after its start.')
        if start_at < exam['booking_end']:
            errors.append('Slot start must be at or after the booking deadline.')
    if not errors:
        # Strict comparisons allow one slot to start exactly when another ends.
        overlap = get_db().execute(
            "SELECT 1 FROM slots WHERE examiner_id = ? AND status = 'Scheduled' "
            'AND start_at < ? AND end_at > ? AND id != ? LIMIT 1',
            (g.user['id'], end_at, start_at, slot_id or 0),
        ).fetchone()
        if overlap:
            errors.append('This slot overlaps another slot on your schedule.')
    return (start_at, end_at, capacity), errors


def get_slot_form_context(exam_id, slot_id):
    slot = get_owned_slot(slot_id) if slot_id is not None else None
    exam = get_assigned_exam(slot['exam_id'] if slot is not None else exam_id)
    now = now_ist()
    if slot is None and not slot_creation_open(exam, now):
        abort(403, description='Slots can be created only in the Slot Creation phase and window.')
    if slot is not None and not slot_changes_open(slot, now):
        abort(403, description='You can change a scheduled slot for an active exam only before booking starts.')
    return exam, slot


@bp.route('/exams/<int:exam_id>/slots/new', methods=('GET', 'POST'))
@bp.route('/slots/<int:slot_id>/edit', methods=('GET', 'POST'))
@role_required('Examiner', ('Approved',))
def slot_form(exam_id=None, slot_id=None):
    errors = []
    if request.method == 'POST':
        values = request.form
        connection = get_db()
        # Lock before rechecking the timeline and overlaps, then save atomically.
        with connection:
            connection.execute('BEGIN IMMEDIATE')
            exam, slot = get_slot_form_context(exam_id, slot_id)
            fields, errors = validate_slot(values, exam, slot_id)
            if not errors and slot is None:
                connection.execute(
                    'INSERT INTO slots (start_at, end_at, capacity, exam_id, examiner_id) VALUES (?, ?, ?, ?, ?)',
                    fields + (exam['id'], g.user['id']),
                )
            elif not errors:
                connection.execute('UPDATE slots SET start_at = ?, end_at = ?, capacity = ? WHERE id = ?', fields + (slot_id,))
        if not errors:
            flash('Slot saved.')
            return redirect(url_for('examiner.my_slots'))
    else:
        exam, slot = get_slot_form_context(exam_id, slot_id)
        values = dict(slot) if slot is not None else {'capacity': 1}
    return render_template('examiner/slot_form.html', exam=exam, slot=slot, values=values, errors=errors), 400 if errors else 200


@bp.post('/slots/<int:slot_id>/remove')
@role_required('Examiner', ('Approved',))
def remove_slot(slot_id):
    connection = get_db()
    try:
        with connection:
            connection.execute('BEGIN IMMEDIATE')
            get_slot_form_context(None, slot_id)
            connection.execute('DELETE FROM slots WHERE id = ?', (slot_id,))
    except sqlite3.IntegrityError:
        abort(400, description='This slot is referenced by history and cannot be removed.')
    flash('Slot removed.')
    return redirect(url_for('examiner.my_slots'))


@bp.get('/slots/<int:slot_id>/roster')
@role_required('Examiner', ('Approved',))
def slot_roster(slot_id):
    slot = get_owned_slot(slot_id)
    bookings = get_db().execute(
        'SELECT bookings.id, bookings.status, users.name, users.email FROM bookings '
        'JOIN users ON users.id = bookings.student_id '
        "WHERE bookings.slot_id = ? AND bookings.status IN ('Booked', 'Completed') ORDER BY users.name, bookings.id",
        (slot_id,),
    ).fetchall()
    return render_template('examiner/roster.html', slot=slot, bookings=bookings)
