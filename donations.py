
import os
import uuid

from datetime import datetime
from zoneinfo import ZoneInfo
from functools import wraps

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    abort,
    current_app
)

from flask_login import (
    login_required,
    current_user
)

from PIL import Image, ImageOps

from models import db, User, Donation


donation_bp = Blueprint("donation", __name__)

IST = ZoneInfo("Asia/Kolkata")

Image.MAX_IMAGE_PIXELS = 20_000_000


def current_time():
    return datetime.now(IST).replace(tzinfo=None)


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


def expire_donations():

    Donation.query.filter(
        Donation.status == "available",
        Donation.expiry_time <= current_time()
    ).update(
        {"status": "expired"},
        synchronize_session=False
    )

    db.session.commit()


def save_image(file):

    if not file or not file.filename:
        return None

    allowed_formats = {"JPEG", "PNG", "WEBP"}

    with Image.open(file.stream) as img:

        if img.format not in allowed_formats:
            raise ValueError("Unsupported image format")

        if img.width * img.height > 20_000_000:
            raise ValueError("Image is too large")

        img = ImageOps.exif_transpose(img)
        img = img.convert("RGB")
        img.thumbnail((1200, 1200))

        filename = uuid.uuid4().hex + ".jpg"

        folder = os.path.join(
            current_app.root_path,
            "static",
            "uploads"
        )

        os.makedirs(folder, exist_ok=True)

        path = os.path.join(folder, filename)

        img.save(path, "JPEG", quality=85)

        return filename


@donation_bp.route(
    "/donate",
    methods=["GET", "POST"]
)
@role_required("donor")
def donate_food():

    if request.method == "POST":

        food_name = request.form.get(
            "food_name", ""
        ).strip()

        food_type = request.form.get(
            "food_type", ""
        )

        description = request.form.get(
            "description", ""
        ).strip()

        pickup_address = request.form.get(
            "pickup_address", ""
        ).strip()

        storage_condition = request.form.get(
            "storage_condition", ""
        ).strip()

        allergens = request.form.get(
            "allergens", ""
        ).strip()

        if not all([
            food_name,
            food_type,
            description,
            pickup_address,
            storage_condition,
            allergens
        ]):

            flash("Please fill all fields.", "danger")

            return render_template("donate_food.html")

        if (
            len(food_name) > 150
            or len(description) > 2000
            or len(pickup_address) > 255
            or len(storage_condition) > 150
            or len(allergens) > 255
        ):

            flash("Input exceeds allowed length.", "danger")

            return render_template("donate_food.html")

        if food_type not in [
            "Vegetarian",
            "Non-Vegetarian",
            "Vegan"
        ]:

            flash("Invalid food type.", "danger")

            return render_template("donate_food.html")

        try:

            quantity = int(
                request.form.get("quantity", "")
            )

            preparation_time = datetime.fromisoformat(
                request.form.get("preparation_time", "")
            )

            expiry_time = datetime.fromisoformat(
                request.form.get("expiry_time", "")
            )

            if (
                preparation_time.tzinfo is not None
                or expiry_time.tzinfo is not None
            ):
                raise ValueError("Invalid date format")

        except (ValueError, TypeError):

            flash("Invalid quantity or date.", "danger")

            return render_template("donate_food.html")

        now = current_time()

        if not 1 <= quantity <= 100000:

            flash(
                "Enter a valid number of servings.",
                "danger"
            )

            return render_template("donate_food.html")

        if preparation_time > now:

            flash(
                "Preparation time cannot be in the future.",
                "danger"
            )

            return render_template("donate_food.html")

        if (
            expiry_time <= now
            or expiry_time <= preparation_time
        ):

            flash(
                "Enter a valid future collection deadline.",
                "danger"
            )

            return render_template("donate_food.html")

        if request.form.get("safety_confirm") != "yes":

            flash(
                "Please confirm the food safety declaration.",
                "danger"
            )

            return render_template("donate_food.html")

        try:

            image_name = save_image(
                request.files.get("image")
            )

        except (
            OSError,
            ValueError,
            Image.DecompressionBombError
        ):

            flash(
                "Upload a valid JPG, PNG or WEBP image.",
                "danger"
            )

            return render_template("donate_food.html")

        donation = Donation(
            donor_id=current_user.id,
            food_name=food_name,
            food_type=food_type,
            description=description,
            quantity=quantity,
            preparation_time=preparation_time,
            expiry_time=expiry_time,
            pickup_address=pickup_address,
            storage_condition=storage_condition,
            allergens=allergens,
            image=image_name,
            status="available"
        )

        try:

            db.session.add(donation)
            db.session.commit()

        except Exception:

            db.session.rollback()

            if image_name:

                path = os.path.join(
                    current_app.root_path,
                    "static",
                    "uploads",
                    image_name
                )

                try:
                    os.remove(path)
                except OSError:
                    pass

            current_app.logger.exception(
                "Donation creation failed"
            )

            flash(
                "Unable to save donation. Try again.",
                "danger"
            )

            return render_template("donate_food.html")

        flash(
            "Food donation added successfully!",
            "success"
        )

        return redirect(
            url_for("donation.my_donations")
        )

    return render_template("donate_food.html")


@donation_bp.route("/my-donations")
@role_required("donor")
def my_donations():

    expire_donations()

    donations = Donation.query.filter_by(
        donor_id=current_user.id
    ).order_by(
        Donation.id.desc()
    ).all()

    return render_template(
        "my_donations.html",
        donations=donations
    )


@donation_bp.route("/available-food")
@role_required("ngo")
def available_food():

    if not current_user.is_verified:

        flash(
            "Your NGO account must be verified first.",
            "warning"
        )

        return redirect(url_for("ngo_dashboard"))

    expire_donations()

    food_type = request.args.get("food_type", "")

    query = Donation.query.filter(
        Donation.status == "available",
        Donation.expiry_time > current_time()
    )

    if food_type in [
        "Vegetarian",
        "Non-Vegetarian",
        "Vegan"
    ]:

        query = query.filter_by(food_type=food_type)

    donations = query.order_by(
        Donation.expiry_time.asc()
    ).all()

    return render_template(
        "available_food.html",
        donations=donations,
        food_type=food_type
    )


@donation_bp.route(
    "/accept-donation/<int:donation_id>",
    methods=["POST"]
)
@role_required("ngo")
def accept_donation(donation_id):

    if not current_user.is_verified:
        abort(403)

    if request.form.get("safety_review") != "yes":

        flash(
            "Please review the food safety information.",
            "warning"
        )

        return redirect(
            url_for("donation.available_food")
        )

    updated = Donation.query.filter(
        Donation.id == donation_id,
        Donation.status == "available",
        Donation.ngo_id.is_(None),
        Donation.expiry_time > current_time()
    ).update(
        {
            "status": "accepted",
            "ngo_id": current_user.id
        },
        synchronize_session=False
    )

    db.session.commit()

    if updated == 1:

        flash(
            "Donation accepted successfully!",
            "success"
        )

    else:

        flash(
            "Donation is expired or no longer available.",
            "warning"
        )

    return redirect(
        url_for("donation.accepted_donations")
    )


@donation_bp.route("/accepted-donations")
@role_required("ngo")
def accepted_donations():

    donations = Donation.query.filter_by(
        ngo_id=current_user.id
    ).order_by(
        Donation.id.desc()
    ).all()

    return render_template(
        "accepted_donations.html",
        donations=donations,
        now=current_time()
    )


@donation_bp.route(
    "/cancel-donation/<int:donation_id>",
    methods=["POST"]
)
@role_required("donor")
def cancel_donation(donation_id):

    updated = Donation.query.filter(
        Donation.id == donation_id,
        Donation.donor_id == current_user.id,
        Donation.status == "available",
        Donation.expiry_time > current_time()
    ).update(
        {"status": "cancelled"},
        synchronize_session=False
    )

    db.session.commit()

    if updated == 1:

        flash("Donation cancelled.", "success")

    else:

        flash(
            "This donation cannot be cancelled.",
            "warning"
        )

    return redirect(
        url_for("donation.my_donations")
    )


@donation_bp.route(
    "/verify-ngo/<int:user_id>",
    methods=["POST"]
)
@role_required("admin")
def verify_ngo(user_id):

    user = db.get_or_404(User, user_id)

    if user.role != "ngo":
        abort(400)

    user.is_verified = True

    db.session.commit()

    flash(
        "NGO verified successfully!",
        "success"
    )

    return redirect(url_for("admin_dashboard"))
