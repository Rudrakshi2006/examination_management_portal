import sqlite3

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from auth import role_required, validate_profile
from db import get_db
from scheduling import get_slot, now_ist, occupied_seats, slot_is_eligible, slots_with_occupancy

bp = Blueprint('student', __name__, url_prefix='/student')
PUBLISHED_RESULTS = (
    'SELECT bookings.id AS booking_id, evaluations.id AS evaluation_id, evaluations.total, '
    'evaluations.remarks, exams.name AS exam_name, exams.maximum_marks, exams.published_at, '
    'examiner.name AS examiner_name FROM evaluations JOIN bookings ON bookings.id = evaluations.booking_id '
    'JOIN exams ON exams.id = bookings.exam_id JOIN users AS examiner ON examiner.id = evaluations.examiner_id '
    "WHERE bookings.student_id = ? AND bookings.status = 'Completed' AND exams.published_at IS NOT NULL "
)


@bp.get('/dashboard')
@role_required('Student', ('Active',))
def dashboard():
    now = now_ist()
    open_exams = get_db().execute(
        "SELECT exams.id, exams.name, courses.code AS course_code, exams.booking_end "
        'FROM exams JOIN courses ON courses.id = exams.course_id '
        "WHERE exams.archived = 0 AND exams.phase = 'Booking Open' "
        'AND exams.booking_start <= ? AND ? < exams.booking_end ORDER BY exams.booking_end, exams.id',
        (now, now),
    ).fetchall()
    return render_template('student/dashboard.html', exams=open_exams, bookings=student_bookings(now, upcoming=True))


def booking_is_open(exam, now):
    return exam['phase'] == 'Booking Open' and exam['booking_start'] <= now < exam['booking_end']


@bp.get('/exams')
@role_required('Student', ('Active',))
def exams():
    query = request.args.get('q', '').strip()
    course = request.args.get('course', '').strip()
    exam_type = request.args.get('type', '').strip()
    db = get_db()
    rows = db.execute(
        'SELECT exams.*, courses.code AS course_code, courses.name AS course_name '
        'FROM exams JOIN courses ON courses.id = exams.course_id WHERE exams.archived = 0 '
        "AND (? = '' OR instr(lower(exams.name), lower(?)) > 0) "
        "AND (? = '' OR CAST(courses.id AS TEXT) = ?) "
        "AND (? = '' OR exams.exam_type = ? COLLATE NOCASE) ORDER BY exams.name, exams.id",
        (query, query, course, course, exam_type, exam_type),
    ).fetchall()
    courses = db.execute(
        'SELECT DISTINCT courses.id, courses.code, courses.name FROM courses '
        'JOIN exams ON exams.course_id = courses.id WHERE exams.archived = 0 ORDER BY courses.code'
    ).fetchall()
    types = db.execute('SELECT DISTINCT exam_type COLLATE NOCASE FROM exams WHERE archived = 0 ORDER BY exam_type').fetchall()
    now = now_ist()
    open_ids = {exam['id'] for exam in rows if booking_is_open(exam, now)}
    return render_template('student/exams.html', exams=rows, courses=courses, types=types,
                           query=query, course=course, exam_type=exam_type, open_ids=open_ids)


def get_exam(exam_id):
    if not 0 < exam_id <= 9223372036854775807:
        abort(404, description='Exam not found.')
    exam = get_db().execute(
        'SELECT exams.*, courses.code AS course_code FROM exams JOIN courses ON courses.id = exams.course_id '
        'WHERE exams.id = ? AND exams.archived = 0', (exam_id,),
    ).fetchone()
    if exam is None:
        abort(404, description='Exam not found.')
    return exam


def active_booking(exam_id):
    return get_db().execute(
        "SELECT id FROM bookings WHERE student_id = ? AND exam_id = ? AND status IN ('Booked', 'Completed')",
        (g.user['id'], exam_id),
    ).fetchone()


@bp.get('/exams/<int:exam_id>')
@role_required('Student', ('Active',))
def exam_slots(exam_id):
    exam = get_exam(exam_id)
    now = now_ist()
    is_open = booking_is_open(exam, now)
    slots = []
    if is_open:
        slots = [slot for slot in slots_with_occupancy(exam_id) if slot_is_eligible(slot, exam, now)]
    return render_template('student/exam_slots.html', exam=exam, slots=slots, is_open=is_open,
                           already_booked=active_booking(exam_id) is not None)


@bp.post('/slots/<int:slot_id>/book')
@role_required('Student', ('Active',))
def book_slot(slot_id):
    if not 0 < slot_id <= 9223372036854775807:
        abort(404, description='Slot not found.')
    db = get_db()
    # Take the write lock before checking eligibility, duplicates or the last seat.
    with db:
        db.execute('BEGIN IMMEDIATE')
        slot = get_slot(slot_id)
        if slot is None:
            abort(404, description='Slot not found.')
        exam = get_exam(slot['exam_id'])
        now = now_ist()
        if not booking_is_open(exam, now):
            abort(400, description='Booking is closed for this exam.')
        if not slot_is_eligible(slot, exam, now):
            abort(400, description='This slot is unavailable for booking.')
        if active_booking(exam['id']):
            abort(400, description='You already have a booking for this exam.')
        if occupied_seats(slot_id) >= slot['capacity']:
            abort(400, description='This slot is full. Choose another slot.')
        booking_id = db.execute(
            'INSERT INTO bookings (student_id, exam_id, slot_id, created_at) VALUES (?, ?, ?, ?)',
            (g.user['id'], exam['id'], slot_id, now),
        ).lastrowid
        db.execute(
            "INSERT INTO booking_events (booking_id, actor_id, action, new_slot_id, created_at) VALUES (?, ?, 'Booked', ?, ?)",
            (booking_id, g.user['id'], slot_id, now),
        )
    flash('Slot booked.')
    return redirect(url_for('student.schedule'))


def can_cancel(booking, now):
    return booking['status'] == 'Booked' and now < booking['booking_end'] and now < booking['start_at']


@bp.post('/bookings/<int:booking_id>/cancel')
@role_required('Student', ('Active',))
def cancel_booking(booking_id):
    if not 0 < booking_id <= 9223372036854775807:
        abort(404, description='Booking not found.')
    db = get_db()
    with db:
        db.execute('BEGIN IMMEDIATE')
        booking = db.execute(
            'SELECT bookings.*, exams.booking_end, slots.start_at FROM bookings '
            'JOIN exams ON exams.id = bookings.exam_id JOIN slots ON slots.id = bookings.slot_id '
            'WHERE bookings.id = ? AND bookings.student_id = ?', (booking_id, g.user['id']),
        ).fetchone()
        if booking is None:
            abort(404, description='Booking not found.')
        now = now_ist()
        if not can_cancel(booking, now):
            abort(400, description='Only a booked slot can be cancelled before both the booking deadline and slot start.')
        db.execute("UPDATE bookings SET status = 'Cancelled' WHERE id = ?", (booking_id,))
        db.execute(
            "INSERT INTO booking_events (booking_id, actor_id, action, old_slot_id, created_at) VALUES (?, ?, 'Cancelled', ?, ?)",
            (booking_id, g.user['id'], booking['slot_id'], now),
        )
    flash('Booking cancelled.')
    return redirect(url_for('student.history'))


def student_bookings(now, *, upcoming=False):
    bookings = get_db().execute(
        'SELECT bookings.*, exams.name AS exam_name, exams.booking_end, slots.start_at, slots.end_at, '
        'courses.code AS course_code, users.name AS examiner_name FROM bookings '
        'JOIN exams ON exams.id = bookings.exam_id JOIN courses ON courses.id = exams.course_id '
        'JOIN slots ON slots.id = bookings.slot_id JOIN users ON users.id = slots.examiner_id '
        "WHERE bookings.student_id = ? AND (NOT ? OR (bookings.status = 'Booked' AND slots.start_at > ?)) "
        'ORDER BY CASE WHEN ? THEN slots.start_at END, bookings.id DESC',
        (g.user['id'], upcoming, now, upcoming),
    ).fetchall()
    return [dict(booking, cancellable=can_cancel(booking, now)) for booking in bookings]


@bp.get('/schedule')
@role_required('Student', ('Active',))
def schedule():
    now = now_ist()
    return render_template('student/bookings.html', bookings=student_bookings(now, upcoming=True), upcoming=True)


@bp.get('/history')
@role_required('Student', ('Active',))
def history():
    now = now_ist()
    return render_template('student/bookings.html', bookings=student_bookings(now), upcoming=False)


@bp.get('/results')
@role_required('Student', ('Active',))
def results():
    rows = get_db().execute(PUBLISHED_RESULTS + 'ORDER BY exams.published_at DESC, bookings.id DESC', (g.user['id'],)).fetchall()
    return render_template('student/results.html', results=rows)


@bp.get('/results/<int:booking_id>')
@role_required('Student', ('Active',))
def result_detail(booking_id):
    if not 0 < booking_id <= 9223372036854775807:
        abort(404, description='Published result not found.')
    db = get_db()
    result = db.execute(PUBLISHED_RESULTS + 'AND bookings.id = ?', (g.user['id'], booking_id)).fetchone()
    if result is None:
        abort(404, description='Published result not found.')
    scores = db.execute(
        'SELECT rubrics.name, rubrics.maximum_marks, evaluation_scores.marks FROM evaluation_scores '
        'JOIN rubrics ON rubrics.id = evaluation_scores.rubric_id WHERE evaluation_id = ? ORDER BY rubrics.id',
        (result['evaluation_id'],),
    ).fetchall()
    return render_template('student/result_detail.html', result=result, scores=scores)


@bp.route('/profile', methods=('GET', 'POST'))
@role_required('Student', ('Active',))
def profile():
    values = {field: g.user[field] for field in ('name', 'email', 'contact', 'department')}
    errors = []
    if request.method == 'POST':
        values, errors = validate_profile(request.form)
        if not errors:
            db = get_db()
            try:
                with db:
                    db.execute(
                        'UPDATE users SET name = ?, email = ?, contact = ?, department = ? WHERE id = ?',
                        (values['name'], values['email'], values['contact'], values['department'], g.user['id']),
                    )
            except sqlite3.IntegrityError:
                errors.append('That email is already registered. Use another email.')
            else:
                flash('Profile saved.')
                return redirect(url_for('student.profile'))
    return render_template('student/profile.html', values=values, errors=errors), 400 if errors else 200
