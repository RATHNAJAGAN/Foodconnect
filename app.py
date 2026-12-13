import os
import click

from functools import wraps

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    abort
)

from flask_login import (
    LoginManager,
    login_user,
    logout_user,
    login_required,
    current_user
)

from flask_wtf.csrf import CSRFProtect
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from email_validator import (
    validate_email,
    EmailNotValidError
)

from config import Config
from models import (
    db,
    User,
    Donation,
    Delivery,
    Notification
)

from tracking import tracking_bp, socketio
from donations import (
    donation_bp,
    expire_donations,
    current_time
)


# ==========================================
# APPLICATION CONFIGURATION
# ==========================================

app = Flask(__name__)

app.config.from_object(Config)

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"


# ==========================================
# DATABASE INITIALIZATION
# ==========================================

db.init_app(app)


# ==========================================
# DONATION BLUEPRINT REGISTRATION
# ==========================================

app.register_blueprint(donation_bp)

app.register_blueprint(tracking_bp)

socketio.init_app(app)
# ==========================================
# CSRF PROTECTION
# ==========================================

csrf = CSRFProtect(app)


# ==========================================
# LOGIN MANAGER
# ==========================================

login_manager = LoginManager(app)

login_manager.login_view = "login"

login_manager.login_message = (
    "Please login to continue."
)

login_manager.login_message_category = "warning"


# ==========================================
# CREATE UPLOAD DIRECTORY
# ==========================================

os.makedirs(
    os.path.join(
        app.root_path,
        app.config["UPLOAD_FOLDER"]
    ),
    exist_ok=True
)


# ==========================================
# LOAD LOGGED-IN USER
# ==========================================

@login_manager.user_loader
def load_user(user_id):

    try:
        return db.session.get(
            User,
            int(user_id)
        )

    except (ValueError, TypeError):
        return None


# ==========================================
# ROLE-BASED ACCESS CONTROL
# ==========================================

def role_required(role):

    def decorator(function):

        @wraps(function)
        @login_required
        def wrapper(*args, **kwargs):

            if current_user.role != role:
                abort(403)

            return function(*args, **kwargs)

        return wrapper

    return decorator


# ==========================================
# HOME PAGE
# ==========================================

@app.route("/")
def home():

    return render_template("index.html")


# ==========================================
# DATABASE CONNECTION TEST
# ==========================================

@app.route("/test-db")
def test_database():

    try:

        db.session.execute(text("SELECT 1"))

        return {
            "status": "success",
            "message": (
                "FoodConnect database connected successfully!"
            )
        }

    except Exception:

        db.session.rollback()

        app.logger.exception(
            "Database connection failed"
        )

        return {
            "status": "error",
            "message": "Database connection failed"
        }, 500


# ==========================================
# USER REGISTRATION
# ==========================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        name = request.form.get(
            "name", ""
        ).strip()

        email = request.form.get(
            "email", ""
        ).strip().lower()

        phone = request.form.get(
            "phone", ""
        ).strip()

        password = request.form.get(
            "password", ""
        )

        confirm_password = request.form.get(
            "confirm_password", ""
        )

        role = request.form.get(
            "role", ""
        ).strip().lower()

        address = request.form.get(
            "address", ""
        ).strip()

        # Required field validation

        if not all([
            name,
            email,
            phone,
            password,
            confirm_password,
            role,
            address
        ]):

            flash(
                "Please fill all required fields.",
                "danger"
            )

            return render_template("register.html")

        # Name and address validation

        if len(name) > 100 or len(address) > 255:

            flash(
                "Name or address is too long.",
                "danger"
            )

            return render_template("register.html")

        # Email validation

        try:

            email = validate_email(
                email,
                check_deliverability=False
            ).normalized.lower()

        except EmailNotValidError:

            flash(
                "Invalid email address.",
                "danger"
            )

            return render_template("register.html")

        if len(email) > 150:

            flash(
                "Email is too long.",
                "danger"
            )

            return render_template("register.html")

        # Mobile number validation

        if (
            len(phone) != 10
            or not phone.isascii()
            or not phone.isdigit()
        ):

            flash(
                "Enter a valid 10-digit mobile number.",
                "danger"
            )

            return render_template("register.html")

        # Password validation

        if not 8 <= len(password) <= 128:

            flash(
                "Password must contain 8 to 128 characters.",
                "danger"
            )

            return render_template("register.html")

        if password != confirm_password:

            flash(
                "Passwords do not match.",
                "danger"
            )

            return render_template("register.html")

        # Role validation
        # Admin accounts cannot be created through registration

        if role not in [
            "donor",
            "ngo",
            "volunteer"
        ]:

            flash(
                "Invalid user role.",
                "danger"
            )

            return render_template("register.html")

        # Check existing email

        existing_user = User.query.filter_by(
            email=email
        ).first()

        if existing_user:

            flash(
                "Email already registered.",
                "danger"
            )

            return render_template("register.html")

        # Create user account

        user = User(
            name=name,
            email=email,
            phone=phone,
            role=role,
            address=address,
            is_verified=False
        )

        user.set_password(password)

        try:

            db.session.add(user)
            db.session.commit()

        except IntegrityError:

            db.session.rollback()

            flash(
                "Registration failed. Email may already exist.",
                "danger"
            )

            return render_template("register.html")

        flash(
            "Registration successful! Please login.",
            "success"
        )

        return redirect(url_for("login"))

    return render_template("register.html")


# ==========================================
# UPDATED ROLE-BASED USER LOGIN
# ==========================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if current_user.is_authenticated:

        return redirect(url_for("dashboard"))

    if request.method == "POST":

        email = request.form.get(
            "email", ""
        ).strip().lower()

        password = request.form.get(
            "password", ""
        )

        selected_role = request.form.get(
            "role", ""
        ).strip().lower()

        # Allowed login roles

        allowed_roles = [
            "donor",
            "ngo",
            "volunteer",
            "admin"
        ]

        # Validate selected role

        if selected_role not in allowed_roles:

            flash(
                "Please select your login role.",
                "danger"
            )

            return render_template("login.html")

        # Validate required fields

        if not email or not password:

            flash(
                "Please enter your email and password.",
                "danger"
            )

            return render_template("login.html")

        # Validate input length

        if len(email) > 150 or len(password) > 128:

            flash(
                "Invalid login credentials.",
                "danger"
            )

            return render_template("login.html")

        # Find registered user

        user = User.query.filter_by(
            email=email
        ).first()

        # Verify email and password

        if not user or not user.check_password(password):

            flash(
                "Invalid email or password.",
                "danger"
            )

            return render_template("login.html")

        # Verify selected role against database

        if user.role != selected_role:

            flash(
                "Incorrect login role. Please select "
                "the role associated with your account.",
                "danger"
            )

            return render_template("login.html")

        # Login successful

        login_user(user)

        role_names = {
            "donor": "Food Donor",
            "ngo": "NGO",
            "volunteer": "Volunteer",
            "admin": "Administrator"
        }

        flash(
            f"Welcome, {user.name}! "
            f"Logged in as {role_names[user.role]}.",
            "success"
        )

        return redirect(url_for("dashboard"))

    return render_template("login.html")


# ==========================================
# MAIN DASHBOARD ROUTE
# ==========================================

@app.route("/dashboard")
@login_required
def dashboard():

    dashboards = {
        "donor": "donor_dashboard",
        "ngo": "ngo_dashboard",
        "volunteer": "volunteer_dashboard",
        "admin": "admin_dashboard"
    }

    endpoint = dashboards.get(
        current_user.role
    )

    if endpoint is None:

        abort(403)

    return redirect(url_for(endpoint))


# ==========================================
# DONOR DASHBOARD
# ==========================================

@app.route("/donor/dashboard")
@role_required("donor")
def donor_dashboard():

    # Update expired donations

    expire_donations()

    # Get current donor's donations

    donations = Donation.query.filter_by(
        donor_id=current_user.id
    ).all()

    # Calculate donation statistics

    stats = {

        "total": len(donations),

        "active": sum(
            d.status == "available"
            for d in donations
        ),

        "accepted": sum(
            d.status == "accepted"
            for d in donations
        ),

        "completed": sum(
            d.status == "delivered"
            for d in donations
        ),

        "meals": sum(
            d.quantity
            for d in donations
            if d.status == "delivered"
        )

    }

    return render_template(
        "donor_dashboard.html",
        stats=stats
    )


# ==========================================
# NGO DASHBOARD
# ==========================================

@app.route("/ngo/dashboard")
@role_required("ngo")
def ngo_dashboard():

    # Update expired donations

    expire_donations()

    # Get donations accepted by current NGO

    accepted = Donation.query.filter_by(
        ngo_id=current_user.id
    ).all()

    # Calculate NGO statistics

    stats = {

        "available": Donation.query.filter(
            Donation.status == "available",
            Donation.expiry_time > current_time()
        ).count() if current_user.is_verified else 0,

        "accepted": sum(
            d.status == "accepted"
            for d in accepted
        ),

        "received": sum(
            d.status == "delivered"
            for d in accepted
        ),

        "meals": sum(
            d.quantity
            for d in accepted
            if d.status == "delivered"
        )

    }

    return render_template(
        "ngo_dashboard.html",
        stats=stats
    )


# ==========================================
# VOLUNTEER DASHBOARD
# ==========================================

@app.route("/volunteer/dashboard")
@role_required("volunteer")
def volunteer_dashboard():

    deliveries = Delivery.query.filter_by(
        volunteer_id=current_user.id
    ).all()

    stats = {
        "assigned": sum(
            d.status == "assigned"
            for d in deliveries
        ),

        "active": sum(
            d.status in [
                "picked_up",
                "in_transit",
                "awaiting_confirmation"
            ]
            for d in deliveries
        ),

        "completed": sum(
            d.status == "delivered"
            for d in deliveries
        ),

        "meals": sum(
            d.donation.quantity
            for d in deliveries
            if d.status == "delivered"
        )
    }

    return render_template(
        "volunteer_dashboard.html",
        stats=stats
    )


# ==========================================
# ADMIN DASHBOARD
# ==========================================

@app.route("/admin/dashboard")
@role_required("admin")
def admin_dashboard():

    # Get all registered users

    users = User.query.order_by(
        User.id.desc()
    ).all()

    # Calculate user statistics

    stats = {

        "total": User.query.count(),

        "donors": User.query.filter_by(
            role="donor"
        ).count(),

        "ngos": User.query.filter_by(
            role="ngo"
        ).count(),

        "volunteers": User.query.filter_by(
            role="volunteer"
        ).count()

    }

    return render_template(
        "admin_dashboard.html",
        users=users,
        stats=stats
    )


# ==========================================
# USER LOGOUT
# ==========================================

@app.route("/logout", methods=["POST"])
@login_required
def logout():

    logout_user()

    flash(
        "You have logged out successfully.",
        "success"
    )

    return redirect(url_for("login"))


# ==========================================
# CREATE ADMIN ACCOUNT USING CMD
# ==========================================

@app.cli.command("create-admin")
def create_admin():

    name = click.prompt(
        "Admin name"
    ).strip()

    email = click.prompt(
        "Admin email"
    ).strip().lower()

    # Validate email

    try:

        email = validate_email(
            email,
            check_deliverability=False
        ).normalized.lower()

    except EmailNotValidError:

        click.echo(
            "Invalid email address."
        )

        return

    # Validate name and email length

    if not name or len(name) > 100 or len(email) > 150:

        click.echo(
            "Invalid name or email length."
        )

        return

    # Check duplicate email

    if User.query.filter_by(email=email).first():

        click.echo(
            "Email already registered."
        )

        return

    # Get admin password

    password = click.prompt(
        "Admin password",
        hide_input=True,
        confirmation_prompt=True
    )

    if not 8 <= len(password) <= 128:

        click.echo(
            "Password must contain 8 to 128 characters."
        )

        return

    # Create admin account

    admin = User(

        name=name,

        email=email,

        phone="",

        address="FoodConnect Administration",

        role="admin",

        is_verified=True

    )

    admin.set_password(password)

    try:

        db.session.add(admin)

        db.session.commit()

    except IntegrityError:

        db.session.rollback()

        click.echo(
            "Admin creation failed. Email may already exist."
        )

        return

    click.echo(
        "Admin account created successfully!"
    )


# ==========================================
# APPLICATION STARTUP
# ==========================================

if __name__ == "__main__":

    with app.app_context():
        db.create_all()

    socketio.run(
        app,
        host="0.0.0.0",
        port=int(os.getenv("PORT", "5000")),
        debug=False,
        allow_unsafe_werkzeug=True
    )