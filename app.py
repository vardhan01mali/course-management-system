from flask import Flask, render_template, redirect, url_for, request, flash, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, login_required, logout_user, current_user, UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime
from sqlalchemy import func
import os


app = Flask(__name__)
app.secret_key = "my_super_secure_secret_key"  # <--- Add this


app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///course.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'static/uploads/'
app.config['SYLLABUS_FOLDER'] = 'static/uploads/syllabus/'


# ensure instance folder exists


db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'


# --------------------
# Models
# --------------------
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), nullable=False, unique=True)
    email = db.Column(db.String(150), nullable=False, unique=True)
    password_hash = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), default='student')  # student, teacher, admin
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    courses = db.relationship('Course', backref='teacher', lazy='dynamic')
    enrollments = db.relationship('Enrollment', backref='student', lazy='dynamic')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Course(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    teacher_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    enrollments = db.relationship('Enrollment', backref='course', lazy='dynamic')


class Enrollment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey('course.id'), nullable=False)
    enrolled_at = db.Column(db.DateTime, default=datetime.utcnow)

class Assignment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=False)
    due_date = db.Column(db.Date, nullable=False)
    course_id = db.Column(db.Integer, db.ForeignKey('course.id'))  # optional for backward compatibility
    teacher_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

class Submission(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    assignment_id = db.Column(db.Integer, db.ForeignKey('assignment.id'), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    file_name = db.Column(db.String(300), nullable=False)
    grade = db.Column(db.String(10))
    submitted_on = db.Column(db.DateTime, default=datetime.utcnow)


class Syllabus(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('course.id'), nullable=False)
    file_name = db.Column(db.String(300), nullable=False)
    uploaded_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)


class SyllabusRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('course.id'), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    status = db.Column(db.String(20), default='pending')  # pending, approved, rejected
    requested_at = db.Column(db.DateTime, default=datetime.utcnow)


class Announcement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('course.id'), nullable=False)
    title = db.Column(db.String(150), nullable=False)
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class EnrollmentRequest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('course.id'), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    status = db.Column(db.String(20), default='pending')  # pending, approved, rejected
    requested_at = db.Column(db.DateTime, default=datetime.utcnow)


class LectureSession(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('course.id'), nullable=False)
    started_at = db.Column(db.DateTime, default=datetime.utcnow)
    ended_at = db.Column(db.DateTime)


class Attendance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey('lecture_session.id'), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    marked_at = db.Column(db.DateTime, default=datetime.utcnow)

# --------------------
# Login manager
# --------------------
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# --------------------
# Helpers / decorators
# --------------------
def teacher_required(fn):
    from functools import wraps
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'teacher':
            flash('Teacher access required.', 'warning')
            return redirect(url_for('dashboard'))
        return fn(*args, **kwargs)
    return wrapper

def admin_required(fn):
    from functools import wraps
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            flash('Admin access required.', 'warning')
            return redirect(url_for('dashboard'))
        return fn(*args, **kwargs)
    return wrapper


# --------------------
# Routes
# --------------------
@app.route('/')
def index():
    return render_template('index.html')


@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        username = request.form.get('username').strip()
        email = request.form.get('email').strip().lower()
        password = request.form.get('password')
        role = request.form.get('role') or 'student'
        if User.query.filter((User.username == username) | (User.email == email)).first():
            flash('Username or email already taken.', 'danger')
            return redirect(url_for('signup'))
        user = User(username=username, email=email, role=role)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        flash('Account created. Please login.', 'success')
        return redirect(url_for('login'))
    return render_template('signup.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        email = request.form.get('email').strip().lower()
        password = request.form.get('password')
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            login_user(user)
            flash('Logged in successfully.', 'success')
            return redirect(url_for('dashboard'))
        flash('Invalid credentials.', 'danger')
        return redirect(url_for('login'))
    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out.', 'info')
    return redirect(url_for('index'))



@app.route('/assignments')
@login_required
def assignments():
    if current_user.role == 'teacher':
        assignments = Assignment.query.filter_by(teacher_id=current_user.id).all()
        course_ids = [a.course_id for a in assignments if a.course_id]
        courses_map = {c.id: c for c in Course.query.filter(Course.id.in_(course_ids)).all()} if course_ids else {}
        return render_template('assignments.html', assignments=assignments, submissions_map=None, courses_map=courses_map)
    # students + others
    assignments = Assignment.query.all()
    submissions = []
    submissions_map = {}
    course_ids = [a.course_id for a in assignments if a.course_id]
    courses_map = {c.id: c for c in Course.query.filter(Course.id.in_(course_ids)).all()} if course_ids else {}
    if current_user.role == 'student':
        submissions = Submission.query.filter_by(student_id=current_user.id).all()
        submissions_map = {s.assignment_id: s for s in submissions}
    return render_template('assignments.html', assignments=assignments, submissions_map=submissions_map, courses_map=courses_map)

@app.route('/assignment/new', methods=['GET', 'POST'])
@login_required
def new_assignment():
    if current_user.role != 'teacher':
        abort(403)
    if request.method == 'POST':
        title = request.form['title']
        description = request.form['description']
        due_date = datetime.strptime(request.form['due_date'], '%Y-%m-%d')
        course_id = request.form.get('course_id') or None
        assignment = Assignment(title=title, description=description, due_date=due_date, course_id=course_id, teacher_id=current_user.id)
        db.session.add(assignment)
        db.session.commit()
        flash('Assignment created successfully!')
        return redirect(url_for('assignments'))
    teacher_courses = Course.query.filter_by(teacher_id=current_user.id).all()
    return render_template('new_assignment.html', courses=teacher_courses)

@app.route('/assignment/<int:assignment_id>', methods=['GET', 'POST'])
@login_required
def view_assignment(assignment_id):
    assignment = Assignment.query.get_or_404(assignment_id)
    if request.method == 'POST' and current_user.role == 'student':
        file = request.files['file']
        if file:
            filename = secure_filename(file.filename)
            file.save(app.config['UPLOAD_FOLDER'] + filename)
            submission = Submission(
                assignment_id=assignment.id,
                student_id=current_user.id,
                file_name=filename
            )
            db.session.add(submission)
            db.session.commit()
            flash('Assignment submitted successfully!')
            return redirect(url_for('assignments'))
    submissions = []
    student_submission = None
    if current_user.role == 'teacher':
        submissions = Submission.query.filter_by(assignment_id=assignment.id).all()
    elif current_user.role == 'student':
        student_submission = Submission.query.filter_by(assignment_id=assignment.id, student_id=current_user.id).first()
    return render_template('view_assignment.html', assignment=assignment, submissions=submissions, student_submission=student_submission)

@app.route('/grade/<int:submission_id>', methods=['POST'])
@login_required
def grade_submission(submission_id):
    if current_user.role != 'teacher':
        abort(403)
    grade = request.form['grade']
    submission = Submission.query.get_or_404(submission_id)
    submission.grade = grade
    db.session.commit()
    flash('Grade assigned successfully!')
    return redirect(url_for('view_assignment', assignment_id=submission.assignment_id))

# add course
@app.route('/course/add', methods=['GET', 'POST'])
@login_required
@teacher_required
def add_course():
    if request.method == 'POST':
        title = request.form.get('title').strip()
        description = request.form.get('description').strip()
        if not title:
            flash('Title is required.', 'warning')
            return redirect(url_for('add_course'))
        course = Course(title=title, description=description, teacher_id=current_user.id)
        db.session.add(course)
        db.session.commit()
        flash('Course created.', 'success')
        return redirect(url_for('dashboard'))
    return render_template('add_course.html')


# view course
@app.route('/course/<int:course_id>')
@login_required
def course(course_id):
    course = Course.query.get_or_404(course_id)
    enrolled = False
    if current_user.is_authenticated:
        enrolled = Enrollment.query.filter_by(user_id=current_user.id, course_id=course.id).first() is not None
    syllabus = Syllabus.query.filter_by(course_id=course.id).order_by(Syllabus.uploaded_at.desc()).first()
    course_announcements = Announcement.query.filter_by(course_id=course.id).order_by(Announcement.created_at.desc()).limit(5).all()
    pending_reqs = []
    if current_user.is_authenticated and current_user.role == 'teacher' and current_user.id == course.teacher_id:
        pending_reqs = EnrollmentRequest.query.filter_by(course_id=course.id, status='pending').all()
    # Attendance aggregates
    sessions = LectureSession.query.filter_by(course_id=course.id).order_by(LectureSession.started_at.desc()).all()
    session_ids = [s.id for s in sessions]
    attendance_counts = {}
    if session_ids:
        rows = db.session.query(Attendance.session_id, func.count(Attendance.id)) \
            .filter(Attendance.session_id.in_(session_ids)) \
            .group_by(Attendance.session_id).all()
        attendance_counts = {sid: cnt for sid, cnt in rows}
    active_session = LectureSession.query.filter_by(course_id=course.id, ended_at=None).first()
    student_marked = False
    student_attendance_pct = None
    if current_user.is_authenticated and current_user.role == 'student':
        total_sessions = len(sessions)
        if total_sessions > 0:
            present = Attendance.query.join(LectureSession, Attendance.session_id == LectureSession.id) \
                .filter(LectureSession.course_id == course.id, Attendance.student_id == current_user.id).count()
            student_attendance_pct = round((present / total_sessions) * 100)
        if active_session:
            student_marked = Attendance.query.filter_by(session_id=active_session.id, student_id=current_user.id).first() is not None
    # Teacher class percentage per session
    total_enrolled = Enrollment.query.filter_by(course_id=course.id).count()
    class_pct_per_session = []
    if total_enrolled > 0:
        for s in sessions[::-1]:  # oldest to newest for nicer charts
            count = attendance_counts.get(s.id, 0)
            pct = round((count / total_enrolled) * 100)
            class_pct_per_session.append({'label': s.started_at.strftime('%d %b'), 'pct': pct})
    return render_template(
        'course.html',
        course=course,
        enrolled=enrolled,
        syllabus=syllabus,
        syllabus_request=None,
        announcements=course_announcements,
        pending_requests=pending_reqs,
        sessions=sessions,
        attendance_counts=attendance_counts,
        active_session=active_session,
        student_marked=student_marked,
        student_attendance_pct=student_attendance_pct,
        total_enrolled=total_enrolled,
        class_pct_per_session=class_pct_per_session
    )


# edit course
@app.route('/course/<int:course_id>/edit', methods=['GET', 'POST'])
@login_required
@teacher_required
def edit_course(course_id):
    course = Course.query.get_or_404(course_id)
    if course.teacher_id != current_user.id:
        flash('You are not the owner of this course.', 'danger')
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        course.title = request.form.get('title').strip()
        course.description = request.form.get('description').strip()
        db.session.commit()
        flash('Course updated.', 'success')
        return redirect(url_for('course', course_id=course.id))
    return render_template('edit_course.html', course=course)


# delete course (confirmation)
@app.route('/course/<int:course_id>/delete', methods=['GET', 'POST'])
@login_required
@teacher_required
def delete_course(course_id):
    course = Course.query.get_or_404(course_id)
    if course.teacher_id != current_user.id:
        flash('You are not the owner of this course.', 'danger')
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        # delete enrollments first
        Enrollment.query.filter_by(course_id=course.id).delete()
        db.session.delete(course)
        db.session.commit()
        flash('Course deleted.', 'info')
        return redirect(url_for('dashboard'))
    return render_template('delete_course.html', course=course)


# enroll (student)
@app.route('/course/<int:course_id>/enroll', methods=['GET', 'POST'])
@login_required
def enroll(course_id):
    course = Course.query.get_or_404(course_id)
    if current_user.role != 'student':
        flash('Only students can enroll.', 'warning')
        return redirect(url_for('course', course_id=course.id))
    if Enrollment.query.filter_by(user_id=current_user.id, course_id=course.id).first():
        flash('You are already enrolled.', 'info')
        return redirect(url_for('course', course_id=course.id))
    # create or reset a pending request
    req = EnrollmentRequest.query.filter_by(course_id=course.id, student_id=current_user.id).first()
    if not req:
        req = EnrollmentRequest(course_id=course.id, student_id=current_user.id)
        db.session.add(req)
    else:
        req.status = 'pending'
    db.session.commit()
    flash('Enrollment request sent to teacher.', 'success')
    return redirect(url_for('course', course_id=course.id))


@app.route('/course/<int:course_id>/enroll/requests/<int:req_id>/<action>', methods=['POST'])
@login_required
@teacher_required
def handle_enrollment_request(course_id, req_id, action):
    course = Course.query.get_or_404(course_id)
    if course.teacher_id != current_user.id:
        abort(403)
    req = EnrollmentRequest.query.get_or_404(req_id)
    if req.course_id != course.id:
        abort(404)
    if action not in ['approve', 'reject']:
        abort(400)
    if action == 'approve':
        # create enrollment if not exists
        if not Enrollment.query.filter_by(user_id=req.student_id, course_id=course.id).first():
            db.session.add(Enrollment(user_id=req.student_id, course_id=course.id))
        req.status = 'approved'
    else:
        req.status = 'rejected'
    db.session.commit()
    flash('Enrollment request updated.', 'info')
    return redirect(url_for('course', course_id=course.id))


# unenroll (student)
@app.route('/course/<int:course_id>/unenroll', methods=['POST'])
@login_required
def unenroll(course_id):
    course = Course.query.get_or_404(course_id)
    if current_user.role != 'student':
        flash('Only students can unenroll.', 'warning')
        return redirect(url_for('course', course_id=course.id))
    enrollment = Enrollment.query.filter_by(user_id=current_user.id, course_id=course.id).first()
    if not enrollment:
        flash('You are not enrolled in this course.', 'info')
        return redirect(url_for('course', course_id=course.id))
    db.session.delete(enrollment)
    db.session.commit()
    flash('You have been unenrolled from this course.', 'info')
    return redirect(url_for('dashboard'))


# admin dashboard
@app.route('/admin')
@login_required
@admin_required
def admin():
    users = User.query.order_by(User.created_at.desc()).all()
    courses = Course.query.order_by(Course.created_at.desc()).all()
    return render_template('admin.html', users=users, courses=courses)


# --------------------
# Syllabus routes
# --------------------
@app.route('/course/<int:course_id>/syllabus/upload', methods=['POST'])
@login_required
@teacher_required
def upload_syllabus(course_id):
    course = Course.query.get_or_404(course_id)
    if course.teacher_id != current_user.id:
        flash('Only the course teacher can upload the syllabus.', 'danger')
        return redirect(url_for('course', course_id=course.id))
    file = request.files.get('syllabus')
    if not file:
        flash('Please choose a PDF file.', 'warning')
        return redirect(url_for('course', course_id=course.id))
    filename = secure_filename(file.filename)
    if not filename.lower().endswith('.pdf'):
        flash('Only PDF files are allowed.', 'warning')
        return redirect(url_for('course', course_id=course.id))
    os.makedirs(app.config['SYLLABUS_FOLDER'], exist_ok=True)
    filepath = os.path.join(app.config['SYLLABUS_FOLDER'], filename)
    file.save(filepath)
    syllabus = Syllabus(course_id=course.id, file_name=filename, uploaded_by=current_user.id)
    db.session.add(syllabus)
    db.session.commit()
    flash('Syllabus uploaded.', 'success')
    return redirect(url_for('course', course_id=course.id))


@app.route('/course/<int:course_id>/syllabus/request', methods=['POST'])
@login_required
def request_syllabus(course_id):
    flash('Syllabus access is available to enrolled students automatically.', 'info')
    return redirect(url_for('course', course_id=course_id))


@app.route('/course/<int:course_id>/syllabus/requests/<int:req_id>/<action>', methods=['POST'])
@login_required
@teacher_required
def handle_syllabus_request(course_id, req_id, action):
    course = Course.query.get_or_404(course_id)
    if course.teacher_id != current_user.id:
        flash('Not authorized.', 'danger')
        return redirect(url_for('course', course_id=course.id))
    req = SyllabusRequest.query.get_or_404(req_id)
    if req.course_id != course.id:
        abort(404)
    if action not in ['approve', 'reject']:
        abort(400)
    req.status = 'approved' if action == 'approve' else 'rejected'
    db.session.commit()
    flash('Request updated.', 'info')
    return redirect(url_for('course', course_id=course.id))


@app.route('/course/<int:course_id>/syllabus/download')
@login_required
def download_syllabus(course_id):
    course = Course.query.get_or_404(course_id)
    syllabus = Syllabus.query.filter_by(course_id=course.id).order_by(Syllabus.uploaded_at.desc()).first()
    if not syllabus:
        flash('No syllabus uploaded yet.', 'info')
        return redirect(url_for('course', course_id=course.id))
    if current_user.role == 'teacher' and current_user.id == course.teacher_id:
        return redirect(url_for('static', filename=f"uploads/syllabus/{syllabus.file_name}"))
    if current_user.role == 'student':
        if Enrollment.query.filter_by(user_id=current_user.id, course_id=course.id).first():
            return redirect(url_for('static', filename=f"uploads/syllabus/{syllabus.file_name}"))
        flash('Only enrolled students can access the syllabus.', 'warning')
        return redirect(url_for('course', course_id=course.id))
    flash('Not authorized.', 'danger')
    return redirect(url_for('course', course_id=course.id))


# --------------------
# Attendance routes
# --------------------
@app.route('/course/<int:course_id>/session/start', methods=['POST'])
@login_required
@teacher_required
def start_session(course_id):
    course = Course.query.get_or_404(course_id)
    if course.teacher_id != current_user.id:
        abort(403)
    # ensure no active session
    active = LectureSession.query.filter_by(course_id=course.id, ended_at=None).first()
    if active:
        flash('A session is already active.', 'info')
        return redirect(url_for('course', course_id=course.id))
    sess = LectureSession(course_id=course.id)
    db.session.add(sess)
    db.session.commit()
    flash('Lecture session started.', 'success')
    return redirect(url_for('course', course_id=course.id))


@app.route('/course/<int:course_id>/session/end', methods=['POST'])
@login_required
@teacher_required
def end_session(course_id):
    course = Course.query.get_or_404(course_id)
    if course.teacher_id != current_user.id:
        abort(403)
    sess = LectureSession.query.filter_by(course_id=course.id, ended_at=None).first()
    if not sess:
        flash('No active session to end.', 'info')
        return redirect(url_for('course', course_id=course.id))
    sess.ended_at = datetime.utcnow()
    db.session.commit()
    flash('Lecture session ended.', 'success')
    return redirect(url_for('course', course_id=course.id))


@app.route('/course/<int:course_id>/attendance/mark', methods=['POST'])
@login_required
def mark_attendance(course_id):
    course = Course.query.get_or_404(course_id)
    if current_user.role != 'student':
        abort(403)
    # must be enrolled
    if not Enrollment.query.filter_by(user_id=current_user.id, course_id=course.id).first():
        flash('You must be enrolled to mark attendance.', 'warning')
        return redirect(url_for('course', course_id=course.id))
    sess = LectureSession.query.filter_by(course_id=course.id, ended_at=None).first()
    if not sess:
        flash('No active session right now.', 'info')
        return redirect(url_for('course', course_id=course.id))
    existing = Attendance.query.filter_by(session_id=sess.id, student_id=current_user.id).first()
    if existing:
        flash('Attendance already marked.', 'info')
        return redirect(url_for('course', course_id=course.id))
    att = Attendance(session_id=sess.id, student_id=current_user.id)
    db.session.add(att)
    db.session.commit()
    flash('Attendance marked.', 'success')
    return redirect(url_for('course', course_id=course.id))


# --------------------
# Announcements
# --------------------
@app.route('/course/<int:course_id>/announcement/new', methods=['GET', 'POST'])
@login_required
@teacher_required
def new_announcement(course_id):
    course = Course.query.get_or_404(course_id)
    if course.teacher_id != current_user.id:
        flash('Not authorized.', 'danger')
        return redirect(url_for('course', course_id=course.id))
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        body = request.form.get('body', '').strip()
        if not title or not body:
            flash('Title and body are required.', 'warning')
            return redirect(url_for('new_announcement', course_id=course.id))
        ann = Announcement(course_id=course.id, title=title, body=body)
        db.session.add(ann)
        db.session.commit()
        flash('Announcement posted.', 'success')
        return redirect(url_for('course', course_id=course.id))
    return render_template('new_announcement.html', course=course)


@app.route('/dashboard')
@login_required
def dashboard():
    if current_user.role == 'teacher':
        courses = Course.query.filter_by(teacher_id=current_user.id).order_by(Course.created_at.desc()).all()
        # pending enrollment requests across teacher courses
        course_ids = [c.id for c in courses]
        pending_enroll = EnrollmentRequest.query.filter(EnrollmentRequest.course_id.in_(course_ids), EnrollmentRequest.status=='pending').order_by(EnrollmentRequest.requested_at.desc()).all()
    elif current_user.role == 'admin':
        courses = Course.query.order_by(Course.created_at.desc()).all()
        pending_enroll = []
    else:
        courses = Course.query.order_by(Course.created_at.desc()).all()
        pending_enroll = []
    # latest announcements across courses
    announcements = Announcement.query.order_by(Announcement.created_at.desc()).limit(10).all()
    return render_template('dashboard.html', courses=courses, announcements=announcements, pending_enroll=pending_enroll)


@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    if request.method == 'POST':
        current_user.full_name = request.form.get('full_name') or None
        current_user.roll_number = request.form.get('roll_number') or None
        db.session.commit()
        flash('Profile updated.', 'success')
        return redirect(url_for('profile'))
    return render_template('profile.html')


# error handlers
@app.errorhandler(404)
def not_found(e):
    return render_template('error.html', message='Page not found (404)'), 404


@app.errorhandler(500)
def server_error(e):
    return render_template('error.html', message='Server error (500)'), 500


# --------------------
# CLI / Quick setup helpers
# --------------------
@app.cli.command('create-db')
def create_db():
    """Create database (flask create-db)."""
    db.create_all()
    print('Database created.')


@app.cli.command('create-admin')
def create_admin():
    """Create an admin user (flask create-admin)."""
    username = input('Admin username: ').strip()
    email = input('Admin email: ').strip().lower()
    password = input('Admin password: ').strip()
    if User.query.filter((User.username == username) | (User.email == email)).first():
        print('User exists.')
        return
    admin = User(username=username, email=email, role='admin')
    admin.set_password(password)
    db.session.add(admin)
    db.session.commit()
    print('Admin created.')


# --------------------
# Start
# --------------------
if __name__ == "__main__":
    with app.app_context():
        db.create_all()
        # Lightweight schema guard: add assignment.course_id if missing (SQLite only)
        try:
            res = db.session.execute(db.text("PRAGMA table_info('assignment')"))
            cols = [row[1] for row in res]
            if 'course_id' not in cols:
                db.session.execute(db.text("ALTER TABLE assignment ADD COLUMN course_id INTEGER"))
                db.session.commit()
            # Add user.full_name and user.roll_number if missing
            res2 = db.session.execute(db.text("PRAGMA table_info('user')"))
            cols2 = [row[1] for row in res2]
            if 'full_name' not in cols2:
                db.session.execute(db.text("ALTER TABLE user ADD COLUMN full_name VARCHAR(120)"))
            if 'roll_number' not in cols2:
                db.session.execute(db.text("ALTER TABLE user ADD COLUMN roll_number VARCHAR(50)"))
            db.session.commit()
        except Exception:
            pass
    app.run(debug=True,port=8000)

