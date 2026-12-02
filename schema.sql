-- Additive initialization: never drop existing tables or accounts.
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL CHECK (length(trim(name)) BETWEEN 1 AND 100),
    email TEXT NOT NULL COLLATE NOCASE UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('Admin', 'Student', 'Examiner')),
    status TEXT NOT NULL,
    contact TEXT NOT NULL DEFAULT '',
    department TEXT NOT NULL DEFAULT '',
    CHECK (
        (role IN ('Admin', 'Student') AND status IN ('Active', 'Inactive'))
        OR (role = 'Examiner' AND status IN ('Pending', 'Approved', 'Inactive'))
    )
);

CREATE UNIQUE INDEX IF NOT EXISTS one_admin ON users (role) WHERE role = 'Admin';

CREATE TABLE IF NOT EXISTS courses (
    id INTEGER PRIMARY KEY,
    code TEXT NOT NULL COLLATE NOCASE UNIQUE CHECK (length(trim(code)) BETWEEN 1 AND 30),
    name TEXT NOT NULL CHECK (length(trim(name)) BETWEEN 1 AND 100),
    description TEXT NOT NULL DEFAULT '' CHECK (length(description) <= 2000),
    archived INTEGER NOT NULL DEFAULT 0 CHECK (archived IN (0, 1))
);

-- Canonical YYYY-MM-DDTHH:MM timestamps, all in IST (UTC+05:30).
CREATE TABLE IF NOT EXISTS exams (
    id INTEGER PRIMARY KEY,
    course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE RESTRICT,
    name TEXT NOT NULL CHECK (length(trim(name)) BETWEEN 1 AND 100),
    exam_type TEXT NOT NULL CHECK (length(trim(exam_type)) BETWEEN 1 AND 50),
    duration_minutes INTEGER NOT NULL CHECK (duration_minutes BETWEEN 1 AND 1440),
    maximum_marks INTEGER NOT NULL CHECK (maximum_marks BETWEEN 1 AND 10000),
    creation_start TEXT NOT NULL,
    creation_end TEXT NOT NULL,
    booking_start TEXT NOT NULL,
    booking_end TEXT NOT NULL,
    phase TEXT NOT NULL DEFAULT 'Draft' CHECK (phase IN ('Draft', 'Slot Creation', 'Booking Open', 'Closed', 'Completed')),
    archived INTEGER NOT NULL DEFAULT 0 CHECK (archived IN (0, 1)),
    published_at TEXT,
    CHECK (creation_start < creation_end AND creation_end <= booking_start AND booking_start < booking_end)
);
CREATE INDEX IF NOT EXISTS exams_course ON exams(course_id);

CREATE TABLE IF NOT EXISTS examiner_assignments (
    exam_id INTEGER NOT NULL REFERENCES exams(id) ON DELETE RESTRICT,
    examiner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    PRIMARY KEY (exam_id, examiner_id)
);

CREATE TABLE IF NOT EXISTS rubrics (
    id INTEGER PRIMARY KEY,
    exam_id INTEGER NOT NULL REFERENCES exams(id) ON DELETE RESTRICT,
    name TEXT NOT NULL COLLATE NOCASE CHECK (length(trim(name)) BETWEEN 1 AND 100),
    maximum_marks INTEGER NOT NULL CHECK (maximum_marks BETWEEN 1 AND 10000),
    description TEXT NOT NULL DEFAULT '' CHECK (length(description) <= 2000),
    UNIQUE (exam_id, name)
);

-- Canonical IST minute timestamps, matching the exam timeline.
CREATE TABLE IF NOT EXISTS slots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    exam_id INTEGER NOT NULL REFERENCES exams(id) ON DELETE RESTRICT,
    examiner_id INTEGER NOT NULL,
    start_at TEXT NOT NULL,
    end_at TEXT NOT NULL,
    capacity INTEGER NOT NULL CHECK (typeof(capacity) = 'integer' AND capacity BETWEEN 1 AND 10000),
    status TEXT NOT NULL DEFAULT 'Scheduled' CHECK (status IN ('Scheduled', 'Closed')),
    CHECK (start_at < end_at),
    FOREIGN KEY (exam_id, examiner_id) REFERENCES examiner_assignments(exam_id, examiner_id) ON DELETE RESTRICT,
    UNIQUE (id, exam_id)
);
CREATE INDEX IF NOT EXISTS slots_examiner_time ON slots(examiner_id, status, start_at);
CREATE INDEX IF NOT EXISTS slots_exam ON slots(exam_id);

CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    exam_id INTEGER NOT NULL REFERENCES exams(id) ON DELETE RESTRICT,
    slot_id INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Booked' CHECK (status IN ('Booked', 'Cancelled', 'Completed')),
    FOREIGN KEY (slot_id, exam_id) REFERENCES slots(id, exam_id) ON DELETE RESTRICT
);
CREATE UNIQUE INDEX IF NOT EXISTS bookings_one_per_exam ON bookings(student_id, exam_id)
    WHERE status IN ('Booked', 'Completed');
CREATE INDEX IF NOT EXISTS bookings_by_slot ON bookings(slot_id, status);
CREATE INDEX IF NOT EXISTS bookings_by_student ON bookings(student_id);

CREATE TABLE IF NOT EXISTS booking_events (
    id INTEGER PRIMARY KEY,
    booking_id INTEGER NOT NULL REFERENCES bookings(id) ON DELETE RESTRICT,
    actor_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    action TEXT NOT NULL CHECK (action IN ('Booked', 'Cancelled', 'Rescheduled', 'Completed')),
    old_slot_id INTEGER REFERENCES slots(id) ON DELETE RESTRICT,
    new_slot_id INTEGER REFERENCES slots(id) ON DELETE RESTRICT,
    reason TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS booking_events_by_booking ON booking_events(booking_id, id);

CREATE TABLE IF NOT EXISTS evaluations (
    id INTEGER PRIMARY KEY,
    booking_id INTEGER NOT NULL UNIQUE REFERENCES bookings(id) ON DELETE RESTRICT,
    examiner_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    total INTEGER NOT NULL CHECK (typeof(total) = 'integer' AND total BETWEEN 0 AND 10000),
    remarks TEXT NOT NULL DEFAULT '' CHECK (length(remarks) <= 2000),
    submitted_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS evaluation_scores (
    evaluation_id INTEGER NOT NULL REFERENCES evaluations(id) ON DELETE RESTRICT,
    rubric_id INTEGER NOT NULL REFERENCES rubrics(id) ON DELETE RESTRICT,
    marks INTEGER NOT NULL CHECK (typeof(marks) = 'integer' AND marks BETWEEN 0 AND 10000),
    PRIMARY KEY (evaluation_id, rubric_id)
);
