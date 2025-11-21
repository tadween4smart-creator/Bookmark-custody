# Flask Bookmark App (SQLite) — Simple Login + Password Reset + Admin Dashboard

This is a small demo Flask application that uses SQLite to store users and bookmarks.

Features:
- Register, login, logout
- Add and delete simple bookmarks
- Change password (when logged in)
- "Forgot password" flow (no email): generates a reset link you can use to set a new password
- Admin dashboard:
  - List users
  - Deactivate a user (admin action changes the user's password to a random value and marks them inactive)
  - Activate a user
  - Admin can set a user's password

Important: This is a demo. The password-reset flow does not send emails — it shows a link on the page for convenience. In production you must integrate a proper email delivery service and secure secrets.

Quick start:

1. Create a virtual environment and install dependencies
   python -m venv venv
   source venv/bin/activate  # Windows: venv\Scripts\activate
   pip install -r requirements.txt

2. Run the app
   export FLASK_APP=app.py
   export FLASK_ENV=development
   flask run

   Or just:
   python app.py

3. Open http://127.0.0.1:5000

Default admin:
- A default admin user is created automatically on first run:
  username: admin
  password: admin

Change the admin password immediately using the admin dashboard or by setting an environment SECRET_KEY and customizing the initial admin creation logic.

Notes:
- The admin "deactivate" operation both marks the user inactive and changes their password to a random value (per your request "deactivate any user by change his password").
- The reset token expires after 1 hour.
- For production:
  - Use a secure SECRET_KEY via environment variables.
  - Use HTTPS.
  - Configure real email for password reset instead of displaying the link.
  - Add CSRF protection (e.g., Flask-WTF forms).