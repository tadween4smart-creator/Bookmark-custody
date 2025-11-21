from datetime import datetime
import os

from flask import (
    Flask, render_template, redirect, url_for, request,
    flash, abort
)
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager, UserMixin, login_user, login_required,
    current_user, logout_user
)

# Configuration
app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-change-me')
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get(
    'DATABASE_URL', 'sqlite:///bookmarks.db'
)
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'


# Models
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)  # Keeping the name for compatibility
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    bookmarks = db.relationship('Bookmark', backref='owner', lazy=True)

    def set_password(self, password):
        # Store password in plain text (INSECURE - for development only)
        self.password_hash = password

    def check_password(self, password):
        # Compare plain text passwords (INSECURE - for development only)
        return self.password_hash == password

    def get_id(self):
        return str(self.id)


class Bookmark(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200))
    url = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)


# User loader
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# Create DB and a default admin if none exist
first_request = True

@app.before_request
def setup_db():
    global first_request
    if first_request:
        db.create_all()
        admin = User.query.filter_by(username='admin').first()
        if admin is None:
            admin = User(username='admin', is_admin=True)
            admin.set_password('admin')  # Stored in plain text
            db.session.add(admin)
            db.session.commit()
            app.logger.info('Created default admin user with username "admin" and password "admin".')
        first_request = False


# Routes
@app.route('/')
def index():
    if current_user.is_authenticated:
        bookmarks = Bookmark.query.filter_by(user_id=current_user.id).order_by(Bookmark.created_at.desc()).all()
        return render_template('index.html', bookmarks=bookmarks)
    return render_template('index.html', bookmarks=None)


@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        if not username or not password:
            flash('Username and password are required.', 'danger')
            return redirect(url_for('register'))
        existing = User.query.filter_by(username=username).first()
        if existing:
            flash('Username already exists.', 'danger')
            return redirect(url_for('register'))
        user = User(username=username)
        user.set_password(password)  # Stored in plain text
        db.session.add(user)
        db.session.commit()
        flash('Registration successful. You can now log in.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        if user and user.is_active and user.check_password(password):  # Plain text comparison
            login_user(user)
            flash('Logged in successfully.', 'success')
            return redirect(url_for('index'))
        if user and not user.is_active:
            flash('Your account is deactivated. Contact an admin.', 'danger')
        else:
            flash('Invalid username or password.', 'danger')
    return render_template('login.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You are logged out.', 'info')
    return redirect(url_for('index'))


@app.route('/add_bookmark', methods=['POST'])
@login_required
def add_bookmark():
    title = request.form.get('title', '').strip()
    url_val = request.form.get('url', '').strip()
    if not url_val:
        flash('URL is required to save a bookmark.', 'danger')
        return redirect(url_for('index'))
    bm = Bookmark(title=title or url_val, url=url_val, user_id=current_user.id)
    db.session.add(bm)
    db.session.commit()
    flash('Bookmark added.', 'success')
    return redirect(url_for('index'))


@app.route('/delete_bookmark/<int:bm_id>', methods=['POST'])
@login_required
def delete_bookmark(bm_id):
    bm = Bookmark.query.get_or_404(bm_id)
    if bm.user_id != current_user.id and not current_user.is_admin:
        abort(403)
    db.session.delete(bm)
    db.session.commit()
    flash('Bookmark deleted.', 'info')
    return redirect(url_for('index'))


@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    if request.method == 'POST':
        old = request.form.get('old_password', '')
        new = request.form.get('new_password', '')
        if not current_user.check_password(old):  # Plain text comparison
            flash('Current password is incorrect.', 'danger')
            return redirect(url_for('profile'))
        if not new:
            flash('New password required.', 'danger')
            return redirect(url_for('profile'))
        current_user.set_password(new)  # Stored in plain text
        db.session.commit()
        flash('Password changed successfully.', 'success')
        return redirect(url_for('index'))
    return render_template('profile.html')


# Password reset (no email): request -> show token/link; reset via link
@app.route('/reset_password_request', methods=['GET', 'POST'])
def reset_password_request():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    reset_link = None
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        user = User.query.filter_by(username=username).first()
        if user:
            # Simple token generation without cryptography
            import time
            token = f"reset_{user.username}_{int(time.time())}"
            reset_link = url_for('reset_password', token=token, _external=True)
            flash('Password reset link generated. In a real app this would be emailed.', 'info')
        else:
            flash('If that username exists, a reset link will be provided. (No user found)', 'info')
    return render_template('reset_request.html', reset_link=reset_link)


@app.route('/reset_password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    
    # Simple token parsing without cryptography
    try:
        if not token.startswith('reset_'):
            flash('Invalid reset token.', 'danger')
            return redirect(url_for('reset_password_request'))
        
        parts = token.split('_')
        if len(parts) != 3:
            flash('Invalid reset token.', 'danger')
            return redirect(url_for('reset_password_request'))
            
        username = parts[1]
        token_time = int(parts[2])
        current_time = int(datetime.now().timestamp())
        
        # Check if token is expired (1 hour)
        if current_time - token_time > 3600:
            flash('The reset link has expired.', 'danger')
            return redirect(url_for('reset_password_request'))
            
    except (ValueError, IndexError):
        flash('Invalid reset token.', 'danger')
        return redirect(url_for('reset_password_request'))

    user = User.query.filter_by(username=username).first_or_404()
    if request.method == 'POST':
        new_password = request.form.get('password', '')
        if not new_password:
            flash('Password required.', 'danger')
            return redirect(url_for('reset_password', token=token))
        user.set_password(new_password)  # Stored in plain text
        user.is_active = True  # ensure reactivated on reset
        db.session.commit()
        flash('Password reset successful. You can now log in.', 'success')
        return redirect(url_for('login'))
    return render_template('reset_password.html', username=username)


# Admin dashboard
def admin_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            abort(403)
        return f(*args, **kwargs)
    return decorated


@app.route('/admin')
@login_required
@admin_required
def admin_dashboard():
    users = User.query.order_by(User.created_at.desc()).all()
    return render_template('admin.html', users=users)


@app.route('/admin/deactivate/<int:user_id>', methods=['POST'])
@login_required
@admin_required
def admin_deactivate(user_id):
    if current_user.id == user_id:
        flash('Admins cannot deactivate themselves.', 'danger')
        return redirect(url_for('admin_dashboard'))
    user = User.query.get_or_404(user_id)
    user.is_active = False
    # "Deactivate by changing password" - set a simple deactivated password
    user.set_password('deactivated_account')
    db.session.commit()
    flash(f'User {user.username} deactivated.', 'info')
    return redirect(url_for('admin_dashboard'))


@app.route('/admin/activate/<int:user_id>', methods=['POST'])
@login_required
@admin_required
def admin_activate(user_id):
    user = User.query.get_or_404(user_id)
    user.is_active = True
    db.session.commit()
    flash(f'User {user.username} re-activated.', 'success')
    return redirect(url_for('admin_dashboard'))


@app.route('/admin/set_password/<int:user_id>', methods=['POST'])
@login_required
@admin_required
def admin_set_password(user_id):
    user = User.query.get_or_404(user_id)
    new_pw = request.form.get('new_password', '')
    if not new_pw:
        flash('New password required.', 'danger')
        return redirect(url_for('admin_dashboard'))
    user.set_password(new_pw)  # Stored in plain text
    user.is_active = True  # ensure user can log in after admin sets password
    db.session.commit()
    flash(f'Password for {user.username} updated by admin.', 'success')
    return redirect(url_for('admin_dashboard'))


if __name__ == '__main__':
    app.run(debug=True)
