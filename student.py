import sqlite3

from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from auth import role_required, validate_profile
from db import get_db

bp = Blueprint('student', __name__, url_prefix='/student')


@bp.get('/dashboard')
@role_required('Student', ('Active',))
def dashboard():
    return render_template('dashboard.html', role='Student')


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
    return render_template('student/exams.html', exams=rows, courses=courses, types=types,
                           query=query, course=course, exam_type=exam_type)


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
