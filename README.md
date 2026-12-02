# Examination Management Portal — v0.4 Evaluation and results

Day 1 implements SQLite initialization, one locally configured Admin, Student and
Examiner registration, login/logout and protected dashboard placeholders. Students
are Active immediately. Examiners start Pending; only Approved examiners can use
their dashboard. Day 2 adds Admin course/exam management, counts, timelines and
manual phase controls. Day 3 adds People/Exam search, examiner creation,
approval/deactivation, assignments and rubrics. Day 4 adds examiner slot scheduling,
slot rosters and the Admin slot list. Day 5 adds student exam search, booking,
cancellation, schedule, history, and profile editing.
Day 6 adds the Admin bookings list, rescheduling and examiner replacement.
Day 7 adds rubric evaluation and publication of private student results.

## macOS setup and quick demo

Use Python 3.11 or newer. In Terminal, change into this repository, then run:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
mkdir -p instance
python -c 'import getpass, pathlib, secrets; p = pathlib.Path("instance/config.py"); assert not p.exists(), "Local config already exists; edit it instead"; email = input("Admin email: ").strip(); password = getpass.getpass("Admin password (8–128 characters): "); p.write_text("SECRET_KEY = " + repr(secrets.token_hex(32)) + "\nADMIN_NAME = " + repr("Local Administrator") + "\nADMIN_EMAIL = " + repr(email) + "\nADMIN_PASSWORD = " + repr(password) + "\n"); p.chmod(0o600)'
python -m flask --app app init-db
python -m flask --app app init-db
python -m flask --app app run --port 5000
```

Open [the local portal](http://127.0.0.1:5000). Sign in using the Admin credentials
you just entered. Sign out, register a Student, then sign in to see its dashboard.
Sign out and repeat with an Examiner to see the approval-pending page.

The configuration command refuses to overwrite an existing file. For manual
configuration, copy `config.example.py` to `instance/config.py`, fill in all four
settings and generate a secret with `python -c 'import secrets; print(secrets.token_hex(32))'`.
Keep `instance/config.py` private; it and the database are ignored by Git. Never
use the example with empty settings. The database defaults to `instance/emp.sqlite3`.
Changing bootstrap credentials does not alter an existing Admin. After the first
initialization you may remove `ADMIN_PASSWORD` from local configuration.

For later demo sessions:

```sh
source .venv/bin/activate
python -m flask --app app init-db
python -m flask --app app run --port 5000
```

The Flask server is for local development. Bootstrap 5.3.3 CSS and its MIT license
are bundled in `static/vendor/`; pages need no CDN or JavaScript.

## Repeatable verification

```sh
python -m unittest discover -s tests -v
```

Tests use fresh temporary SQLite files, random test secrets and Flask's test client.
They do not modify your local accounts. They cover repeat initialization and
password preservation, registration, role/status enforcement, temporary database
approval and deactivation, validation, CSRF, logout and local CSS delivery.
macOS shell setup and visual browser layout require a local manual check.

## Day 2 upgrade and Admin demo

On an existing Day 1 installation, stop the server and run `python -m flask --app app
init-db` from the activated virtual environment, then restart the server. This adds
`courses` and `exams` without removing users or resetting the Admin password.
The same command works for a fresh installation and is safe to repeat.

1. Sign in as Admin. Check the six dashboard totals. Course/exam counts include
   archived rows; account counts include all statuses. Slots/bookings show zero
   with an explicit label until their tables are introduced in later milestones.
2. Create a course, edit it, then create an exam linked to it. Enter duration and
   maximum marks as positive whole numbers. Type is a short text label, such as
   Practical. Each new exam starts in Draft.
3. Enter all four timeline timestamps as IST, regardless of your Mac's timezone.
   Use creation start < creation end ≤ booking start < booking deadline. Creation
   end may equal booking start. Dates and current phase appear on the exam page.
4. Try overlapping windows; the server shows errors and leaves the saved exam
   unchanged. Change the phase using its separate form. Phase selection is manual,
   independent of the clock; future slot/booking actions must check both. Once the
   booking start is reached, Draft/Slot Creation and later creation-end or
   booking-start edits are rejected to prevent reopening examiner editing.
5. Remove an unused Draft exam or unused course to delete it. Remove a course with
   an exam to archive the course; its exam link remains intact. Remove a non-Draft
   or referenced exam to archive it. Archived records remain listed for Admin and
   are read-only. An existing exam may retain its archived course, but new exams
   cannot select that course.
6. Sign out or sign in as Student/Examiner and try `/admin/courses` directly;
   signed-out users go to login and other roles receive 403.

Day 2 tests run the same Admin checks against a fresh database and a database
first initialized with the original Day 1 users-only schema (fixture under
`tests/fixtures/`). They check that complete existing user rows survive the
upgrade, then exercise counts, CRUD, archival, timing, phases, access control and
CSRF through real routes. Synthetic test-only dependent tables verify reference
preservation and counting; no later-milestone tables or workflows are added to
the application schema.

The Admin route handlers are in `admin.py`: `dashboard`, `courses`, `course_form`,
`remove_course`, `exams`, `exam_form`, `exam_detail`, `change_phase`, `remove_exam`.
`validate_exam` checks submitted course IDs, fields and ordered IST dates;
`get_course` / `get_exam` load records or return 404. The forms extend the existing
shared base and use the original CSRF and `role_required` helpers.

## Day 3 upgrade and demo

With the virtual environment activated, stop the server and run:

```sh
python -m flask --app app init-db
python -m unittest discover -s tests -v
python -m flask --app app run --port 5000
```

Initialization adds `examiner_assignments` and `rubrics` without clearing Day 2
users, courses or exams. It remains safe to repeat. No dependency changes are needed.

1. Register an Examiner through the public form. Sign in to see Pending approval.
   In another browser profile, sign in as Admin, open People, and search by name
   or numeric user ID. Approve the request. The Examiner's next request can reach
   the dashboard without another login.
2. On People, use Create examiner to create an immediately Approved account with
   the same validation and password hashing as public registration. Approval is
   limited to Pending examiners. Deactivation is limited to examiner accounts;
   inactive accounts cannot be reapproved through the Pending approval action.
3. Open a non-archived exam, select an Approved examiner and assign them. The
   exam detail page lists assignments and each examiner's current status. Pending,
   Inactive, Student and Admin accounts cannot be assigned. Duplicate assignments
   are rejected. Assignments remain stored after deactivation and archival.
4. Create a 30-mark DBMS Practical rubric using Query Correctness 15, Execution 10
   and Explanation 5. The running totals are 15/30, 25/30 and 30/30; weights are
   50.00%, 33.33% and 16.67%. Edit and delete a criterion to see totals update.
   Partial rubrics are allowed, but the sum may never exceed the exam maximum.
   Marks are positive whole numbers. Criterion names are unique per exam ignoring
   ASCII letter case. The exam maximum cannot be lowered below its rubric total.
5. Search Exams by name or numeric exam ID; archived matches remain accessible.
   Archived exams display assignments/rubrics read-only. The approved Examiner
   dashboard lists only that logged-in examiner's assignments, including archived
   exams for history. Deactivate them in the Admin profile and refresh their
   dashboard: access is denied immediately on the next request.

Search uses case-insensitive name substrings and exact numeric IDs. `%` and `_`
are literal characters. People includes Students and Examiners in all statuses;
Admin accounts are excluded. A non-archived exam is considered active for Admin
assignment/rubric configuration; phases remain independently controlled.

Day 3 tests run against both fresh databases and databases first initialized using
the preserved Day 2 schema. Complete pre-existing user/course/exam rows are
compared before and after the upgrade. No test writes to your local runtime data.

Evaluation is not implemented. Its later milestone must require an exact rubric
total and freeze criteria/exam maximum after the first evaluation, as specified
in architecture.md.

## Day 4 slot demo

Run `python -m flask --app app init-db` before restarting the app. This adds the
slots table and preserves existing data.

1. As Admin, assign an Approved examiner to an active exam. Set its creation
   window around the current IST time, set booking start and deadline in the
   future, and change its phase to **Slot Creation**.
2. Sign in as the assigned examiner. On **Dashboard**, select **Create slot**
   for that exam. Set the slot start at or after the booking deadline. Leave
   the end blank to use the exam duration. Capacity must be a whole number
   from 1 to 10,000.
3. Try an overlapping slot, then one that starts exactly when the first ends.
   In **My Slots**, open the empty roster and edit or remove a test slot before
   booking starts. Keep one slot for the Admin check.
4. As Admin, open **All Slots** and check the **Slots** dashboard count. Try
   moving the booking deadline past a saved slot's start and confirm the form
   rejects it. To try the edit cutoff without waiting, set creation end and
   booking start to the current IST minute, keeping the creation start earlier
   and the booking deadline in the future. Refresh **My Slots** to see the
   available actions change.

## Day 5 booking demo

Run `python -m flask --app app init-db`, then restart the app. Initialization
adds bookings and booking events and preserves the existing slots and accounts.

1. Use the Day 4 steps to create two slots for one exam, with capacity one on
   the first slot. As Admin, switch the exam to **Booking Open**. Wait until
   the booking start or set it to the current IST minute. The slot creation end
   must be at or before that time, and the booking deadline must still be ahead.
2. As Student A, use **Exams** to search by name and filter by course and type.
   Open the exam and book the one-seat slot. Check **Schedule** and the Examiner
   roster. As Student B in a separate browser session, confirm it shows **Full**.
3. As Student A, confirm another slot for the same exam cannot be booked while
   the booking exists. Cancel it before the deadline. Confirm the original row
   in **History**, the reopened seat and the updated roster. Book again while
   the window remains open. The Admin dashboard counts both booking records.
4. Update your name, email, contact or department in **Profile**. The new email
   is your sign-in address. The existing password still works.

## Day 6 Admin demo

1. Use the Day 5 steps to book a seat and leave another future slot in the same
   exam with room. In **Admin → Bookings**, find the record by student name or
   booking ID. Open it to see the current slot and its event history.
2. Close normal booking from the exam page. Select the other slot in the booking
   detail, enter a reason and move the booking. Check that its ID stays the same,
   history lists both slots, and the student's schedule shows the new time.
   Refresh both rosters to see where the student is now booked.
3. As Admin, assign a second approved examiner to the exam. In **All Slots**, use
   **Replace examiner** on the booked slot. Verify the new examiner can open its
   roster and the former examiner can no longer open it.

Only Booked records for active exams can be moved. Rescheduling can use a
different scheduled future slot in the same exam with an approved examiner
and a seat available. Only scheduled slots for active exams can be reassigned.
Adjacent slots are allowed, and overlapping replacements are rejected.

## Day 7 evaluation and results demo

Run `python -m flask --app app init-db` and restart the app. This adds the
evaluation tables and preserves existing bookings and their event history.

1. Prepare a 30-mark exam with criteria worth 15, 10 and 5. Follow the slot and
   booking steps above. Use a booked slot that has ended, or use a short demo
   slot and wait for it to end.
2. As the assigned examiner, open **My Slots → Roster → Evaluate**. Enter 13,
   8 and 4, add remarks, and save. The booking shows **Completed**. The rubric
   and exam maximum are now locked. As Student, confirm **Results** is empty
   for that exam before publication.
3. As Admin, set the exam to **Closed**. Once the booking deadline has passed
   and every remaining booking is evaluated, choose **Publish results** on
   the exam page. As the evaluated student, check **Results** for 25/30, the
   individual marks, and the remarks. Try the result URL in a different
   student's session to confirm access is denied.

## Viva: form → route → database → page

For Day 3, trace `admin.py:people` / `exams` for GET search, `create_examiner` for
shared `auth.py:validate_account` / `insert_account`, and `approve_examiner` /
`deactivate_examiner` for account-status updates. `assign_examiner` checks the
current exam and examiner inside a write transaction. `rubric_form` checks the
running total before saving; `delete_criterion` scopes the ID to its exam.
`render_exam_detail` loads assignments and totals, while `examiner.py:dashboard`
filters assignments by the logged-in user ID. Weightage is calculated in the
Jinja template, not stored in SQLite.

- `app.py:create_app` loads private configuration, registers the role Blueprints
  and checks POST CSRF tokens in `protect_forms`.
- `db.py:get_db` opens one SQLite connection per request and enables foreign keys.
  `init_db_command` applies `schema.sql` without dropping data, checks for an
  existing Admin and hashes the initial password with Werkzeug.
- `auth.py:register_student` and `register_examiner` call `register` with a fixed
  role. It validates the form, hashes the password and inserts through parameterized
  SQL. The schema rejects duplicate email addresses and invalid roles/statuses.
- `auth.py:login` looks up the normalized email, checks the hash and account status,
  clears the old session, stores the user ID and redirects via `dashboard_url`.
  The session also holds a CSRF token, but no role, status or password.
- `auth.py:load_logged_in_user` reloads the account on every request;
  `role_required` checks its current role and status before the dashboard handlers
  in `admin.py`, `student.py` and `examiner.py` run. Pending examiners use
  `examiner.py:pending`; direct dashboard access returns 403.
- Templates extend `templates/base.html`. `auth.py:logout` clears the session
  after a CSRF-protected POST.

Planning documents remain at the repository root. See `tracker.md` for checks
actually run and AI contributions.
