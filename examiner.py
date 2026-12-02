import re
import sqlite3
from datetime import timedelta

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from auth import role_required
from db import get_db
from scheduling import now_ist, parse_ist, slot_overlaps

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
@role_required('Examiner', ('Pending', 'Approved'))
def pending():
    if g.user['status'] == 'Approved':
        return redirect(url_for('examiner.dashboard'))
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
        'SELECT slots.*, exams.name AS exam_name, exams.archived, exams.booking_start, exams.published_at '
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
    if not errors and slot_overlaps(g.user['id'], start_at, end_at, ignore_slot_id=slot_id):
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
    can_evaluate = not slot['archived'] and not slot['published_at'] and now_ist() >= slot['end_at']
    return render_template('examiner/roster.html', slot=slot, bookings=bookings, can_evaluate=can_evaluate)


def evaluation_context(booking_id, now):
    if not 0 < booking_id <= 9223372036854775807:
        abort(404, description='Booking not found.')
    db = get_db()
    booking = db.execute(
        'SELECT bookings.*, student.name AS student_name, exams.name AS exam_name, '
        'exams.archived, exams.published_at, exams.maximum_marks, slots.end_at '
        'FROM bookings JOIN exams ON exams.id = bookings.exam_id JOIN slots ON slots.id = bookings.slot_id '
        'JOIN users AS student ON student.id = bookings.student_id '
        'JOIN users AS examiner ON examiner.id = slots.examiner_id '
        "WHERE bookings.id = ? AND examiner.id = ? AND examiner.role = 'Examiner' AND examiner.status = 'Approved'",
        (booking_id, g.user['id']),
    ).fetchone()
    if booking is None:
        abort(404, description='Booking not found.')
    if booking['archived'] or booking['published_at'] or booking['status'] != 'Booked':
        abort(400, description='Only a pending evaluation for an active, unpublished exam can be submitted.')
    if now < booking['end_at']:
        abort(400, description='Evaluation opens after the slot ends.')
    criteria = db.execute('SELECT * FROM rubrics WHERE exam_id = ? ORDER BY id', (booking['exam_id'],)).fetchall()
    if sum(criterion['maximum_marks'] for criterion in criteria) != booking['maximum_marks']:
        abort(400, description='The rubric maxima must sum to the exam maximum before evaluation.')
    return booking, criteria


def validate_scores(form, criteria):
    scores, errors = [], []
    expected = {f"score_{criterion['id']}" for criterion in criteria}
    if any(key.startswith('score_') and key not in expected for key in form):
        errors.append('Submit scores only for the criteria on this exam’s rubric.')
    for criterion in criteria:
        values = form.getlist(f"score_{criterion['id']}")
        maximum = criterion['maximum_marks']
        if len(values) != 1 or not re.fullmatch(r'[0-9]{1,5}', values[0]) or int(values[0]) > maximum:
            errors.append(f"Enter one whole-number score from 0 to {maximum} for {criterion['name']}.")
        else:
            scores.append((criterion['id'], int(values[0])))
    remarks = form.get('remarks', '').strip()
    if len(remarks) > 2000:
        errors.append('Remarks can contain up to 2000 characters.')
    return scores, remarks, errors


@bp.route('/bookings/<int:booking_id>/evaluate', methods=('GET', 'POST'))
@role_required('Examiner', ('Approved',))
def evaluate_booking(booking_id):
    if request.method == 'GET':
        booking, criteria = evaluation_context(booking_id, now_ist())
        return render_template('examiner/evaluation_form.html', booking=booking, criteria=criteria, values={})

    db = get_db()
    with db:
        db.execute('BEGIN IMMEDIATE')
        now = now_ist()
        booking, criteria = evaluation_context(booking_id, now)
        scores, remarks, errors = validate_scores(request.form, criteria)
        if not errors:
            total = sum(marks for _, marks in scores)
            evaluation_id = db.execute(
                'INSERT INTO evaluations (booking_id, examiner_id, total, remarks, submitted_at) VALUES (?, ?, ?, ?, ?)',
                (booking_id, g.user['id'], total, remarks, now),
            ).lastrowid
            db.executemany(
                'INSERT INTO evaluation_scores (evaluation_id, rubric_id, marks) VALUES (?, ?, ?)',
                [(evaluation_id, rubric_id, marks) for rubric_id, marks in scores],
            )
            db.execute("UPDATE bookings SET status = 'Completed' WHERE id = ?", (booking_id,))
            db.execute(
                "INSERT INTO booking_events (booking_id, actor_id, action, created_at) VALUES (?, ?, 'Completed', ?)",
                (booking_id, g.user['id'], now),
            )
            db.execute(
                "UPDATE slots SET status = 'Closed' WHERE id = ? AND NOT EXISTS "
                "(SELECT 1 FROM bookings WHERE slot_id = slots.id AND status = 'Booked')", (booking['slot_id'],),
            )
    if errors:
        return render_template('examiner/evaluation_form.html', booking=booking, criteria=criteria,
                               values=request.form, errors=errors), 400
    flash('Evaluation saved.')
    return redirect(url_for('examiner.slot_roster', slot_id=booking['slot_id']))
