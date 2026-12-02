# EMP — Project tracker

[Architecture](architecture.md) · [Plan](plan.md) · [AI and Git rules](rules.md)

- **Current milestone:** EMP-08 QA and UI polish complete.
- **Next action:** EMP-09 is next when requested.
- **Current blocker:** None recorded.
- **Baseline:** Day 6 is `ef11a7bd`. This snapshot includes work through EMP-08.

## Work items

Use **Todo**, **In progress**, **Blocked**, **Ready to verify** or **Done**. Mark Done after the acceptance check passes. Record a commit or PR reference when available.

| ID | Day | Deliverable | Acceptance evidence to record | Status | Commit / PR |
|---|---|---|---|---|---|
| EMP-01 | 1 | Repo, SQLite, login and registration | 14 automated tests pass; detailed Day 1 evidence below | Done | `e596650a` |
| EMP-02 | 2 | Admin home, courses, exams and timing | 15 Day 2 tests pass on each of fresh and Day 1-upgraded databases; all 14 Day 1 tests pass. Counts, CRUD, archival, IST timelines and phase controls verified. | Done | `ad938d55` |
| EMP-03 | 3 | People, assignment, rubrics and admin search | 14 Day 3 checks pass on each of fresh and Day 2-upgraded databases; 72 tests total pass. Approval/assignment/dashboard/deactivation, 15+10+5 rubric, name/ID search and access checks verified. | Done | `bb0812ca` |
| EMP-04 | 4 | Examiner slots and rosters | 11 slot tests pass. Creation gates, edit cutoff, overlap, ownership, Admin counts, history and Day 3 upgrade verified. | Done | `5538761c` |
| EMP-05 | 5 | Student dashboard, bookings, history and profile | All 96 tests passed, including 13 new cases. Last-seat race, duplicate rejection, cancellation, ownership, search, profile and populated Day 4 upgrade verified. | Done | `e5441e10` |
| EMP-06 | 6 | Admin slots/bookings and overrides | All 106 tests passed, including 10 override cases. Search, rescheduling, rollback, examiner eligibility and roster transfer verified. | Done | `ef11a7bd` |
| EMP-07 | 7 | Evaluation and results | All 117 tests passed. Verified 25/30 scoring, rollback, rubric locking, publication, result ownership, attribution and Day 6 upgrade. | Done | `74024a56` |
| EMP-08 | 8 | QA, responsive UI and offline demo | 117 regression tests passed after fixes. Three-role Chrome demo, fresh SQLite initialization, populated Day 6 upgrade, desktop and 375 px layouts, and local Bootstrap with external page requests blocked verified. | Done | This commit |
| EMP-09 | 9 | README, demo data and report | Fresh setup follows README. Report is ≤5 pages with accurate ER diagram and AI declaration. | Todo | — |
| EMP-10 | 9–10 | Video, ZIP and release | Drive link opens incognito. Extracted ZIP runs. Archive matches tagged source and submission confirmed. | Todo | — |

## Acceptance checklist

- [x] Admin exists after initialization and cannot self-register. Pending and inactive examiners cannot operate the dashboard.
- [x] Students and examiners cannot bypass role checks using direct URLs or submitted IDs. Rubric scope, slot and booking ownership, evaluator ownership and result ownership passed.
- [x] Examiner slot creation and Student booking reject requests outside the configured phases and windows.
- [x] Capacity-1 slot becomes Full after booking. Two requests for the final seat yield one confirmed booking.
- [x] A student cannot book two slots for the same exam. Cancellation releases a seat and retains history. Late cancellation fails.
- [x] Admin can reschedule to an eligible future slot. A failed move leaves the original booking and both seat counts intact.
- [x] Admin can replace an examiner with an approved, assigned examiner who has no scheduling conflict. Roster access follows the new assignment.
- [x] Examiner cannot score another examiner's booking. Out-of-range scores fail and valid rubric scores total correctly.
- [x] Published marks and remarks are visible to the correct student. Unpublished results remain hidden.
- [x] Fresh SQLite initialization, offline styling and all three role demos work locally.
- [ ] Verify a clean dependency installation and run the extracted release ZIP locally.

## Session log

Append one row per actual session. Use calendar dates in IST. Enter only checks you ran. Record a blocker here with the next action if you cannot resolve it in-session.

| Date | Time spent | Items worked on | Verification / result | Commit or PR | Next action |
|---|---:|---|---|---|---|
| 25 Nov 2026 | Not measured | EMP-01 / v0.1 Foundation | `python -m unittest discover -s tests -v`: 14 tests passed on Windows / Python 3.11.9. Git ignore rules checked. Initial missing CLI app context fixed; two test-helper errors corrected before final passing run. | — (no commit or push) | User runs macOS demo; EMP-02 remains Todo. |
| 25 Nov 2026 | Not measured | EMP-02 / Day 2 Admin setup | `python -m unittest discover -s tests -v`: final run 44 tests passed in 16.186 seconds (15 fresh + 15 Day 1 upgrade + 14 unchanged Foundation tests). Initial test-helper argument collision fixed; final run has no errors. | — (unstaged, no commit or push) | Manual browser/Mac demo; EMP-03 remains Todo. |
| 25 Nov 2026 | Not measured | EMP-03 / v0.2 | Final `python -m unittest discover -s tests -v`: 72 tests passed in 73.695 seconds (44 existing + 14 Day 3 checks on each of fresh and Day 2-upgraded databases). | — (unstaged, no commit or push) | Manual browser/Mac demo; EMP-04 remains Todo. |
| 29 Nov 2026 | Not measured | EMP-04 | `python -B -m unittest discover -s tests -v` passed 83 tests in 44.679 seconds on Windows and Python 3.11.9. | — (local, uncommitted) | Run the Day 4 browser demo. |
| 29 Nov 2026 | Not measured | EMP-05 / v0.3 | `python -B -m unittest discover -s tests -v` passed all 96 tests in 670.110 seconds on Windows and Python 3.11.9. | — (local, uncommitted) | Run the Day 5 browser demo. |
| 29 Nov 2026 | Not measured | EMP-06 | `python -B -m unittest discover -s tests -v` passed all 106 tests in 768.886 seconds on Windows and Python 3.11.9. | — (local, uncommitted) | Run the Day 6 browser demo. |
| 30 Nov 2026 | Not measured | EMP-04 through EMP-06 publication verification | Isolated snapshots checked with the full suite on Windows / Python 3.11.9. Day 4: 83 passed, Day 5: 96 passed, Day 6: 106 passed. | `ef11a7bd` | Run the browser demo. |
| 29 Nov 2026 | Not measured | EMP-07 / v0.4 | Full discovery across all seven test files passed 117 tests in 367.391 seconds on Windows and Python 3.11.9. | — (local, uncommitted) | Run the Day 7 browser demo. |
| 29 Nov 2026 | Not measured | EMP-08 | Initial full suite passed 117 tests. Final full suite passed 117 tests in 348.498 seconds on Windows and Python 3.11.9. Three-role Chrome flow, responsive layout and local stylesheets verified. | — (local, unstaged and uncommitted) | EMP-09 when requested. |
| 2 Dec 2026 | Not measured | EMP-07 and EMP-08 publication verification | Full isolated regression suites on Windows / Python 3.11.9. Day 7 and Day 8 each passed all 117 tests. The focused checks passed, including approval refresh and timestamp table rendering. | This commit | Continue with the next milestone when requested. |

### Day 1 verification evidence — 25 November 2026 IST

All checks below ran through Flask's test client / CLI runner against fresh temporary
SQLite databases. The temporary approval/deactivation changes did not touch a local
demo database. Final run: **14 tests, OK**; no remaining automated failures.

| Check actually run | Result |
|---|---|
| Initialize twice, with a changed bootstrap password on second run | Exactly one Admin; original password hash still verifies; existing Student preserved. |
| Seeded Admin signs in | Redirects to Admin dashboard and page renders. |
| Public Admin registration and submitted role/status tampering | Admin registration GET/CSRF-valid POST return 404; Student stays Active Student; Examiner stays Pending Examiner; one Admin remains. |
| Student registers and signs in | Registration succeeds and Student dashboard renders. |
| Examiner registers and signs in while Pending | Approval-pending page renders; direct Examiner dashboard URL returns 403. |
| Examiner approved in temporary database | Dashboard renders; subsequent login redirects there. |
| Examiner deactivated in temporary database | Existing session immediately denied dashboard/pending page; new login reports inactive account. |
| Signed-out and wrong-role requests | All role dashboards redirect signed-out clients to login; cross-role requests return 403. |
| Duplicate registration and incorrect credentials | Case/whitespace-normalized duplicate rejected with clear message; wrong password, unknown email and SQL-like input rejected. |
| Server-side registration validation | Invalid name/email/password, confirmation mismatch and oversized contact/department rejected without creating users. |
| CSRF and logout | Missing, incorrect and non-ASCII invalid CSRF tokens rejected on every POST route; GET logout rejected; valid POST logout clears access. |
| SQLite constraints and connection configuration | Foreign keys enabled; second Admin, invalid roles and invalid role/status combinations rejected. |
| Offline styling assets | Local Bootstrap 5.3.3 CSS and custom CSS return 200; upstream MIT license bundled. |
| Git exclusions | `git check-ignore` confirms virtual environment, `.env`, private config, database, WAL and Python cache paths ignored. |

Unverified: macOS shell setup, a clean dependency installation, browser visual/mobile
layout and a manual browser demo. No future-milestone feature checks ran. The original
planning documents remain at the root; architecture.md, plan.md and rules.md are unchanged.

### Day 2 verification evidence — 25 November 2026 IST

Verified using Flask's test client / CLI runner, Python 3.11.9 on Windows. Each
Day 2 scenario ran on a fresh temporary database and on a temporary database first
initialized by the Day 1 CLI using the original users-only schema fixture. The
upgrade runs `init-db` twice and compares complete user rows before/after, including
IDs, hashes and statuses. No local runtime database or credentials were changed.

| Check actually run | Result |
|---|---|
| All 14 original Day 1 tests | Pass unchanged, including login, registration, role/status guards, hashing, repeat seed, CSRF and logout. |
| Fresh initialization and Day 1 upgrade | Pass; additive schema works; existing users survive byte-for-byte as row values; existing Admin, Student and Pending Examiner still sign in. |
| Dashboard totals | Course/exam totals include archived rows; Examiner/Student totals match role rows. Absent slots/bookings show labelled zero totals. Synthetic test-only tables also verify nonzero counts when present. |
| Course create/edit/list/delete | Pass; saved names/codes/descriptions render; code normalized; case-insensitive duplicate and invalid fields rejected; unused course deleted. |
| Referenced course removal | Course archived, exam retained and accessible; archived course remains listed with description; archived edits/repeated removal rejected; new exams cannot link to archived course. |
| Exam create/edit/list/detail | Pass; course link, name, duration and marks persist; course can be changed to another active course; all four IST dates and phase render. |
| Timeline validation | Inverted/equal-length/overlapping windows, missing/malformed dates, invalid calendar dates and offset input rejected with saved exam unchanged. Creation end equal to booking start accepted. |
| Field and submitted ID validation | Missing/SQL-like/unknown/oversized course IDs, blank name/type and invalid duration/marks rejected; no invalid exam created. Missing record URLs return 404. |
| Phase controls | Draft, Slot Creation, Booking Open, Closed and Completed persist; unknown phase rejected. At the exact booking-start boundary, Draft/Slot Creation and later creation-end/booking-start edits rejected; safe metadata edit still works. |
| Exam removal and history | Unused Draft exam deleted. Non-Draft exam archived and remains accessible read-only. A synthetic FK-dependent history row prevents Draft deletion and survives archival. |
| Authorization and CSRF | Every Admin GET/POST route denies Students, Pending/Approved Examiners and inactive Admins. Signed-out clients redirect to login. Missing/incorrect CSRF tokens rejected; remove/phase GET requests return 405. |
| Repeat initialization after Day 2 data exists | Users, Admin password, courses and exam data preserved. |

Final result: **44 tests passed, no remaining automated failures**. The first test
run exposed a duplicate `course_id` argument in a test helper; it was corrected.
Review also hardened oversized numeric-ID validation before the final passing run.

Unverified: manual browser visual/mobile layout and macOS shell/demo execution.
Real slot-dependent timeline edits, booking gates and production scheduling records
cannot be exercised until those schemas/features exist in their scheduled phases.
Synthetic tables exist only inside temporary tests. No approval UI, assignments,
rubrics, slots or bookings were implemented. architecture.md records Day 2 storage
and archival choices; plan.md and rules.md remain unchanged and all planning docs
remain at the repository root. Git has no staged files and no commits were made.

### Day 3 verification evidence — 25 November 2026 IST

Flask test client and CLI runner on Windows / Python 3.11.9. All 44 existing tests
were rerun unchanged. Fourteen new scenarios each ran against both a fresh
temporary database and a database first initialized with the preserved Day 2
schema in `tests/fixtures/day2_schema.sql`. Before upgrade, those databases contain
Admin/Student/Pending Examiner accounts, a course and an exam. Complete user,
course and exam rows are compared before/after two initialization runs. Local
runtime data and configuration were not modified.

| Check actually run | Result |
|---|---|
| Existing Day 1/2 tests and schema upgrade | All pass; existing rows, passwords and workflows preserved. Repeated initialization also retains new assignments and rubrics. |
| Public Pending registration → Admin approval → assignment → Examiner dashboard | Pass through real routes, with separate Admin and Examiner clients. The already logged-in Pending examiner gains dashboard access after approval and sees DBMS Practical after assignment. |
| Admin-created examiner | Approved immediately; normalized email, shared validation and Werkzeug hash verified. Submitted role/status fields cannot create another role. Duplicate email and invalid fields rejected. |
| Examiner status actions | Student/Admin/missing/oversized target IDs rejected. Only Pending accounts can be approved; repeated approval/deactivation and approval of an Inactive account rejected. |
| Assignment eligibility | Pending, Inactive, Student, Admin, unknown and malformed/oversized IDs rejected. Duplicate assignment rejected without adding a row. Archived exam assignment rejected. |
| Live deactivation | Already logged-in approved examiner denied dashboard and pending page on next request. Existing assignment remains visible to Admin with Inactive status. |
| Examiner dashboard scope | Two approved examiners see only their own assignments; a query-string examiner ID cannot change scope. Archived assigned exams remain visible for history. |
| People search | Case-insensitive name substring and exact numeric ID find correct Student/Examiner rows; Admin accounts excluded. SQL-like text, literal percent and huge numeric searches return no unintended rows. |
| Exams search | Name and ID find archived exams while excluding unrelated exams. Invalid/SQL-like searches return no unintended rows; archived-record behavior retained. |
| 30-mark DBMS Practical rubric | Added Query Correctness 15, Execution 10, Explanation 5. Running totals 15/30, 25/30 and 30/30 verified; calculated weights 50.00%, 33.33% and 16.67% rendered. Exact-match/incomplete indicators verified. |
| Rubric edits/deletion | Name, description and marks updates persist; total changes to 29/30 after edit and 19/30 after delete. Partial totals allowed. |
| Rubric limits | Invalid/zero/negative/fractional/oversized maxima, missing name, long description and duplicate name rejected. Inserts/edits exceeding exam maximum rejected. Lowering exam maximum below rubric total rejected; increasing it updates displayed weightage. |
| Scoped criterion IDs and archival | Cross-exam criterion edit/delete returns 404. Archived exam retains rubric history and rejects all rubric mutations. |
| Authorization, CSRF and SQL constraints | Every new route denies Student, Pending/Approved Examiner and inactive Admin clients; signed-out clients redirect. Missing/incorrect CSRF tokens rejected. Mutation-only GETs return 405. Assignment uniqueness/FKs and criterion-name uniqueness verified. |

Final combined result: **72 tests passed, no automated failures**. No slots,
bookings or evaluation implementation was added. Evaluation's exact-total gate
and post-evaluation freeze remain scheduled for EMP-07. Manual browser visual/mobile
layout and macOS shell/demo execution remain unverified. README and architecture
record the Day 3 behavior; plan.md and rules.md are unchanged. All planning docs
remain at the root. Nothing was staged, committed or pushed.

### Day 2 release verification — 26 November 2026 IST

Recovered the saved Day 2 tree `a72a2ff546c61bd5e78126f65108fdf4e6556ed0`
and reviewed its delta against the published Day 1 parent. Only this isolated
tracker was updated for the release. `python -m unittest discover -s tests -v`
passed all 44 tests on the isolated snapshot: 14 Foundation tests plus 15 Admin
checks on each of fresh and Day 1-upgraded databases. No Day 3 examiner management,
assignment, rubric or search implementation is included. Existing historical
session entries retain their original dates and outcomes. Manual browser and
macOS execution remain unverified.

### Day 3 release verification — 27 November 2026 IST

Verified that origin/foundation points to the Day 2 parent `ad938d554234d213bc8ea7c5d7865579e17e59c6`.
Recovered the Day 3 tree `1e8f2595299310ee7b26587d7d1616d462faa48a`
in an isolated directory and reviewed the delta against Day 2. The full
`python -m unittest discover -s tests -v` run passed all 72 tests on this exact
snapshot: 44 existing tests plus 14 Day 3 scenarios on each of fresh and
Day 2-upgraded databases. Only the isolated tracker was updated for release;
the published Day 2 audit entries and historical implementation logs are retained.
No slots, bookings, evaluation or runtime files are included. Local working files,
index and HEAD are preserved. Manual browser/mobile layout and macOS execution
remain unverified.

### Day 4 verification evidence — 29 November 2026 IST

Flask test client and CLI runner used temporary SQLite databases. The full suite
passed 83 tests, including 11 new slot scenarios. The existing Admin count test
now exercises the real slots table and retains its synthetic bookings fixture.

| Check | Result |
|---|---|
| Slot creation and lists | Approved owner saved a slot at the booking deadline with the default exam duration. My Slots, the empty roster, Admin All Slots and the Admin count reflected the saved data. |
| Phase, window and input gates | Wrong phase, unassigned exam, early creation and creation at or after the window end were rejected. The exact window start was accepted. Invalid IST times, booking deadline violations and invalid capacity were rejected. |
| Collision and concurrent writes | Cross-exam overlaps and overlapping edits were rejected. Back-to-back slots and the same time for another examiner were accepted. Two simultaneous overlapping requests saved one slot. |
| Ownership and booking cutoff | A different examiner could neither list nor read or change the owner's slot. Edit and removal worked before booking start and were denied at the exact start. Role, approval status and CSRF restrictions passed. |
| History and timeline protection | A test-only foreign key blocked removal of a referenced slot. An archived exam kept the slot and roster accessible as history. The Admin form rejected a booking deadline later than an existing slot start. |
| Upgrade | Repeat initialization of a populated Day 3 database preserved accounts, courses, exams, assignments and rubrics. Slot creation worked after upgrade and survived another initialization. The fixture matched the published Day 3 schema. |

Manual browser operation, mobile layout and macOS were not checked. The roster
shows its empty state because student booking remains scheduled for EMP-05.

### Day 5 verification evidence — 29 November 2026 IST

Used the Flask test client, CLI runner and temporary SQLite databases. All 96
tests passed, including 13 new booking scenarios. The Admin dashboard regression
now counts the real booking table, and the Day 4 roster regression checks its new
empty state.

| Check | Result |
|---|---|
| Final seat and counts | Two students submitted together for a capacity-one slot. One response confirmed the booking and the other reported Full. The database held one booking and one event. The student slot page, Examiner roster and Admin count reflected saved bookings. |
| Booking eligibility | The exact window start was accepted. The wrong phase, early or expired requests, closed slots, inactive examiners, a slot before the deadline and an archived exam were rejected. |
| Duplicate booking and constraints | A second slot for the same exam was rejected. SQLite rejected a duplicate booking and a mismatched exam/slot pair. Completed bookings still consumed capacity and blocked a duplicate. |
| Cancellation and rebooking | Cancellation freed the seat, removed the roster entry and kept the record and event. The student could rebook within the window. A cancelled or completed booking could not be cancelled again. |
| Cancellation timing and ownership | Cancellation succeeded after a manual phase close if the deadline was still ahead. It failed at either cutoff and for another student's booking. Student schedule and history stayed scoped to the signed-in student. Examiner roster ownership and CSRF checks passed. |
| Search and profile | Name search and course/type filters worked, and archived exams stayed hidden. Profile edits affected only the signed-in student. Duplicate and invalid values were rejected, and sign-in worked with the updated email. |
| Populated Day 4 upgrade | The saved Day 4 schema was populated with users, courses, exams, assignments, a rubric and slots. Initialization added bookings and booking events and preserved the earlier rows. A real booking worked after upgrade, and another initialization preserved it and its event. |

Manual browser operation, mobile layout and macOS were not checked. The demo
database was not used for the tests.

### Day 6 verification evidence — 29 November 2026 IST

All 106 tests passed through Flask's test client and CLI runner with temporary
SQLite databases. This includes ten new override tests and all 96 prior cases.

| Check | Result |
|---|---|
| Admin booking search and history | Exact booking ID and case-insensitive student name search returned the expected rows. Archived exam and cancelled booking records remained visible, including their history. |
| Move after booking closes | A Booked record moved in place to a future slot in the same exam after the deadline and original start. Its event stored both slot IDs, the Admin actor, trimmed reason and IST timestamp. The student's schedule and both Examiner rosters reflected the move. |
| Rejected moves | Full, same-slot, other-exam, invalid-ID, elapsed, closed and inactive-examiner targets were rejected. Missing or oversized reasons and moves of cancelled, completed or archived records were rejected. |
| Atomic rollback | A full target preserved the original booking, history and both seat counts. A test that forced the event insert to fail after the update also preserved all of them. |
| Replacement and roster access | Unassigned, pending, inactive, wrong-role, current and invalid examiner selections were rejected. A cross-exam overlap was rejected and adjacent slots were accepted. The slot and booking rows kept their IDs, and roster access moved from the previous examiner to the replacement. |
| Permissions and regression | Student and Examiner clients were denied Admin routes, missing CSRF tokens were rejected, and signed-out access redirected to login. The previous concurrent last-seat and populated upgrade tests passed. |

Manual browser operation, mobile layout and macOS were not checked. Day 6
uses the existing Day 5 schema. Evaluation remains scheduled for EMP-07.

### Day 7 verification evidence — 29 November 2026 IST

All 117 tests passed on temporary SQLite databases, including 11 new evaluation
and publication tests and all 106 prior cases. Ran `python -B -m unittest
discover -s tests -p <test-file> -v` for each of the seven test files in parallel.

| Check | Result |
|---|---|
| Valid scoring | The assigned examiner entered 13, 8 and 4 against maxima 15, 10 and 5. SQLite stored 25/30, all three marks, remarks, author, IST submission time, Completed status and the completion event. The elapsed slot closed when no Booked rows remained. |
| Score validation and rubric freeze | Missing, duplicate, extra, negative, fractional, nonnumeric and excessive scores were rejected without writes. Zero and the exact criterion maximum were accepted. An incomplete rubric blocked scoring. The first evaluation locked criterion creation, edits, deletion and exam maximum changes. Exam metadata could still be edited. |
| Evaluator access | Both GET and POST were denied before slot end, for a different assigned examiner and after deactivation. Duplicate submission, wrong-role access and missing CSRF were rejected. |
| Atomic rollback | A forced failure on the completion-event insert left no evaluation or score rows. The booking stayed Booked, its slot stayed Scheduled and its history stayed intact. |
| Publication and student visibility | Publication was rejected before the deadline, in the wrong phase, with pending evaluations and on repeat submission. Students could not see scores or remarks before publication. After publication, only the booking owner could open the result. Published results survived archival. |
| Evaluator attribution after replacement | The original examiner evaluated the first student in a two-student slot. After replacement, only the new examiner could evaluate the second student. Each published result named its own evaluator. |
| Populated Day 6 upgrade | The saved Day 6 schema included accounts, an exam, assignment, rubric, slots, a booking and a reschedule event. `init-db` added only the two evaluation tables and preserved the existing rows. Evaluation and publication worked after upgrading. Repeating initialization preserved the scores and booking history, and the foreign key check passed. |

Manual browser operation, mobile layout and macOS were not checked. The demo
database was not used for the tests.

### Day 8 verification evidence — 29 November 2026 IST

Ran `python -B -m unittest discover -s tests -p <test-file> -v` for each of the
seven test files. All **117 tests passed** both before and after fixes. Automated
checks and Chrome used temporary SQLite databases and fictional accounts.

| Check | Result |
|---|---|
| Fresh SQLite and populated upgrade | `init-db` seeded Admin on fresh databases. The populated Day 6 fixture retained accounts, exam, rubric, slots, booking and reschedule history after initialization. Evaluation, publication, repeat initialization and the foreign key check passed on that upgraded fixture. |
| Browser, Windows Chrome | Separate signed-in sessions exercised the normal HTML forms. Admin corrected an invalid IST timeline, set up the exam and 15/10/5 rubric, approved and assigned examiners, and opened the phases at valid relative IST times. The Examiner created two adjacent slots. The Student booked the last seat (shown as Full to another student), cancelled, saw the retained history, and rebooked. Admin rescheduled and recorded the reason, then replaced the examiner. The original examiner got 404 for that roster and the replacement could see the booking. |
| Results, Windows Chrome | A separate past-slot fixture took 13 + 8 + 4 through the Examiner form. The result stayed hidden until Admin published it. The owner saw 25/30, criterion scores and remarks. Another signed-in student had an empty results list and got 404 at the exact result URL. |
| Desktop and narrow viewport | At 1280 px and 375 px, checked sign-in, all three dashboards, exam lists, slot tables and result list/detail. Navigation and tables stayed within the page width. Checked invalid sign-in and timeline messages, status badges and the empty results state. Tab focus scrolled the mobile Book action into view. |
| Offline styling | The localhost QA server blocked external page requests via Content Security Policy. Chrome reported the block for a deliberately external stylesheet while serving and applying bundled `bootstrap.min.css` and `style.css` from localhost. |
| Fixes and rechecks | Refreshing the examiner pending page after approval now redirects to the dashboard. Verified in Chrome and added an assertion to the existing approval/deactivation regression. Kept IST timestamps on one line inside horizontally scrollable slot and booking tables. Rechecked slot views and repeated Student booking, cancellation and rebooking at 375 px. |

macOS setup and browser execution, physical mobile devices, a clean dependency
installation and release ZIP extraction were unverified. The browser offline
check used a page-level restriction. Local instance files and production phase
and timing rules were preserved.

## AI use log

Record what Antigravity or Codex actually contributed for the report declaration. Include what you personally ran, reviewed or changed.

| Date | Tool | Contribution | Student verification or edits |
|---|---|---|---|
| 24 Nov 2026 | Codex | Project planning, architecture, tracker and coding rules | Pending |
| 25 Nov 2026 | Codex | Implemented Day 1 Flask app, SQLite/Admin CLI, authentication and guards, CSRF, templates, local Bootstrap/license, tests and README; initialized local Git and ran 14 passing automated tests plus ignore checks. | Student review, macOS setup and manual demo pending; no student-run verification claimed. No commit or push. |
| 25 Nov 2026 | Codex | Implemented EMP-02 Admin counts, course/exam forms and removal/archival, additive schema, IST timelines and phase controls; reused Day 1 guards/CSRF; added fresh/upgrade tests and updated README, architecture and tracker. Ran 44 passing tests including all 14 original tests. | Student review and manual browser/macOS demo pending; no student-run verification claimed. Changes remain unstaged and uncommitted. |
| 25 Nov 2026 | Codex | Implemented EMP-03 People/Exam search, examiner creation/approval/deactivation, assignment, rubric CRUD/totals/weights and scoped Examiner dashboard. Extracted shared account validation/insertion, added additive schema and Day 2 upgrade fixture/tests, updated README/architecture/tracker and ran 72 passing tests. | Student review and manual browser/macOS demo pending; no student-run verification claimed. No staging, commit or push. |
| 29 Nov 2026 | Codex | Implemented EMP-04 slot forms, schedule validation, owner roster, Admin list and count. Added temporary database tests for lifecycle, permissions, overlap and upgrade. Updated README, architecture and tracker after running the 83-test suite. | Student browser demo and review pending. |
| 29 Nov 2026 | Codex | Implemented EMP-05 student pages, transactional booking and cancellation, booking events, roster and count integration, and profile editing using the existing account validation. Ran 96 tests on temporary databases and documented the Day 4 upgrade and Day 5 demo. | Student browser demo and review pending. |
| 29 Nov 2026 | Codex | Implemented EMP-06 Admin booking search and history, transactional rescheduling and examiner replacement. Shared the existing slot eligibility, capacity and overlap rules, added ten override tests and ran the 106-test suite. Updated README, architecture and tracker. | Student browser demo and review pending. |
| 30 Nov 2026 | Codex | Recovered and separated EMP-04 through EMP-06 from the original implementation history. Reviewed the commit slices and ran the isolated milestone suites. Day 4: 83 passed, Day 5: 96 passed, Day 6: 106 passed. | No student-run verification claimed. |
| 29 Nov 2026 | Codex | Implemented EMP-07 rubric scoring, booking completion, rubric locking, Admin publication and private student results. Added eleven tests including rollback and a populated Day 6 upgrade, ran all 117 tests, and documented the demo. | Student browser demo and review pending. |
| 29 Nov 2026 | Codex | Ran the 117-test suite before and after fixes. Exercised the three roles in Chrome with temporary SQLite data, checked desktop and narrow viewports, and verified local Bootstrap with external page requests blocked. Fixed the pending-page redirect and slot timestamp wrapping, extended the approval regression, and recorded the results. | No student-run checks recorded. macOS verification remains pending. |
| 26 Nov 2026 | Codex | Recovered the Day 2 snapshot, reviewed the Day 1 delta, updated this milestone-only tracker and ran 44 passing tests in isolation for the Day 2-only commit. | Student review and manual demo pending; no student-run verification claimed. Current working files, index and local HEAD preserved. |
| 27 Nov 2026 | Codex | Recovered the Day 3 snapshot, reviewed the Day 2 delta, retained the published Day 2 audit entries, updated this isolated tracker and ran all 72 tests for the Day 3-only commit. | Student review and manual browser/macOS demo pending; no student-run verification claimed. Working files, staging area and local HEAD preserved. |
| 2 Dec 2026 | Codex | Recovered and separated EMP-07 and EMP-08 from the original implementation history. Reviewed the commit boundaries and ran the isolated checks. Day 7 and Day 8 each passed all 117 tests. | No student-run verification claimed. |
