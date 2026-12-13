
import math

from functools import wraps

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    abort
)

from flask_login import (
    login_required,
    current_user
)

from flask_socketio import (
    SocketIO,
    join_room,
    emit
)

from sqlalchemy.exc import IntegrityError

from models import (
    db,
    User,
    Donation,
    Delivery,
    Notification,
    utc_now
)

from donations import (
    current_time,
    expire_donations
)


tracking_bp = Blueprint(
    "tracking",
    __name__
)

socketio = SocketIO(
    async_mode="threading"
)


# ==========================================
# ROLE PROTECTION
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
# VALIDATE GPS COORDINATES
# ==========================================

def valid_coordinates(lat, lng):

    try:

        lat = float(lat)
        lng = float(lng)

        if not math.isfinite(lat):
            return None

        if not math.isfinite(lng):
            return None

        if not -90 <= lat <= 90:
            return None

        if not -180 <= lng <= 180:
            return None

        return lat, lng

    except (TypeError, ValueError):

        return None


# ==========================================
# HAVERSINE DISTANCE ALGORITHM
# ==========================================

def calculate_distance(lat1, lon1, lat2, lon2):

    radius = 6371

    lat1 = math.radians(lat1)
    lat2 = math.radians(lat2)

    dlat = lat2 - lat1

    dlon = math.radians(lon2 - lon1)

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    a = max(0, min(1, a))

    c = 2 * math.asin(math.sqrt(a))

    return round(radius * c, 2)


# ==========================================
# NOTIFICATIONS
# ==========================================

def add_notification(user_id, message):

    notification = Notification(
        user_id=user_id,
        message=message
    )

    db.session.add(notification)


def send_live_notification(user_id, message):

    socketio.emit(
        "notification",
        {"message": message},
        to=f"user_{user_id}"
    )


# ==========================================
# SAVE USER LOCATION
# ==========================================

@tracking_bp.route(
    "/location",
    methods=["GET", "POST"]
)
@login_required
def location():

    if request.method == "POST":

        coordinates = valid_coordinates(
            request.form.get("latitude"),
            request.form.get("longitude")
        )

        if coordinates is None:

            flash("Invalid GPS location.", "danger")

            return redirect(
                url_for("tracking.location")
            )

        current_user.latitude = coordinates[0]
        current_user.longitude = coordinates[1]

        db.session.commit()

        flash(
            "Location saved successfully!",
            "success"
        )

        return redirect(url_for("dashboard"))

    return render_template("location.html")


# ==========================================
# SET FOOD PICKUP LOCATION
# ==========================================

@tracking_bp.route(
    "/donation-location/<int:donation_id>",
    methods=["GET", "POST"]
)
@role_required("donor")
def donation_location(donation_id):

    donation = db.get_or_404(
        Donation,
        donation_id
    )

    if donation.donor_id != current_user.id:
        abort(403)

    if donation.status != "available":

        flash(
            "Only available donations can be updated.",
            "warning"
        )

        return redirect(
            url_for("donation.my_donations")
        )

    if request.method == "POST":

        coordinates = valid_coordinates(
            request.form.get("latitude"),
            request.form.get("longitude")
        )

        if coordinates is None:

            flash("Invalid GPS location.", "danger")

            return redirect(
                url_for(
                    "tracking.donation_location",
                    donation_id=donation.id
                )
            )

        donation.latitude = coordinates[0]
        donation.longitude = coordinates[1]

        db.session.commit()

        flash(
            "Food pickup location saved.",
            "success"
        )

        return redirect(
            url_for("donation.my_donations")
        )

    return render_template(
        "location.html",
        donation=donation
    )


# ==========================================
# NEARBY FOOD MATCHING
# ==========================================

@tracking_bp.route("/nearby-food")
@role_required("ngo")
def nearby_food():

    if not current_user.is_verified:

        flash(
            "Your NGO must be verified.",
            "warning"
        )

        return redirect(url_for("ngo_dashboard"))

    if (
        current_user.latitude is None
        or current_user.longitude is None
    ):

        flash(
            "Please save your NGO location first.",
            "warning"
        )

        return redirect(
            url_for("tracking.location")
        )

    radius = request.args.get(
        "radius",
        default=10,
        type=int
    )

    if radius not in [5, 10, 25, 50, 100]:
        radius = 10

    expire_donations()

    donations = Donation.query.filter(
        Donation.status == "available",
        Donation.expiry_time > current_time(),
        Donation.latitude.isnot(None),
        Donation.longitude.isnot(None)
    ).all()

    results = []

    for donation in donations:

        distance = calculate_distance(
            current_user.latitude,
            current_user.longitude,
            donation.latitude,
            donation.longitude
        )

        if distance <= radius:

            results.append({
                "donation": donation,
                "distance": distance
            })

    results.sort(
        key=lambda item: item["distance"]
    )

    return render_template(
        "nearby_food.html",
        results=results,
        radius=radius
    )


# ==========================================
# NGO DELIVERY MANAGEMENT
# ==========================================

@tracking_bp.route("/manage-deliveries")
@role_required("ngo")
def manage_deliveries():

    if not current_user.is_verified:
        abort(403)

    donations = Donation.query.filter_by(
        ngo_id=current_user.id
    ).order_by(
        Donation.id.desc()
    ).all()

    volunteers = User.query.filter_by(
        role="volunteer"
    ).order_by(
        User.name
    ).all()

    return render_template(
        "delivery_management.html",
        donations=donations,
        volunteers=volunteers,
        now=current_time()
    )


# ==========================================
# ASSIGN VOLUNTEER
# ==========================================

@tracking_bp.route(
    "/assign-volunteer/<int:donation_id>",
    methods=["POST"]
)
@role_required("ngo")
def assign_volunteer(donation_id):

    if not current_user.is_verified:
        abort(403)

    donation = db.session.execute(
        db.select(Donation)
        .where(Donation.id == donation_id)
        .with_for_update()
    ).scalar_one_or_none()

    if donation is None:
        abort(404)

    if donation.ngo_id != current_user.id:
        abort(403)

    if (
        donation.status != "accepted"
        or donation.expiry_time <= current_time()
        or donation.delivery is not None
    ):

        db.session.rollback()

        flash(
            "This donation cannot be assigned.",
            "warning"
        )

        return redirect(
            url_for("tracking.manage_deliveries")
        )

    volunteer_id = request.form.get(
        "volunteer_id",
        type=int
    )

    volunteer = User.query.filter_by(
        id=volunteer_id,
        role="volunteer"
    ).first()

    if volunteer is None:

        db.session.rollback()

        flash(
            "Select a valid volunteer.",
            "danger"
        )

        return redirect(
            url_for("tracking.manage_deliveries")
        )

    if (
        donation.latitude is None
        or donation.longitude is None
        or current_user.latitude is None
        or current_user.longitude is None
    ):

        db.session.rollback()

        flash(
            "Pickup and NGO GPS locations must be saved first.",
            "warning"
        )

        return redirect(
            url_for("tracking.manage_deliveries")
        )

    delivery = Delivery(
        donation_id=donation.id,
        volunteer_id=volunteer.id,
        ngo_id=current_user.id,
        status="assigned"
    )

    donation.status = "assigned"

    message = (
        f"New delivery assigned: {donation.food_name}"
    )

    donor_message = (
        f"A volunteer has been assigned to "
        f"{donation.food_name}."
    )

    db.session.add(delivery)

    add_notification(
        volunteer.id,
        message
    )

    add_notification(
        donation.donor_id,
        donor_message
    )

    try:

        db.session.commit()

    except IntegrityError:

        db.session.rollback()

        flash(
            "This donation has already been assigned.",
            "warning"
        )

        return redirect(
            url_for("tracking.manage_deliveries")
        )

    send_live_notification(
        volunteer.id,
        message
    )

    send_live_notification(
        donation.donor_id,
        donor_message
    )

    flash(
        "Volunteer assigned successfully!",
        "success"
    )

    return redirect(
        url_for("tracking.manage_deliveries")
    )


# ==========================================
# VOLUNTEER DELIVERY LIST
# ==========================================

@tracking_bp.route("/volunteer-deliveries")
@role_required("volunteer")
def volunteer_deliveries():

    deliveries = Delivery.query.filter_by(
        volunteer_id=current_user.id
    ).order_by(
        Delivery.id.desc()
    ).all()

    return render_template(
        "volunteer_deliveries.html",
        deliveries=deliveries
    )


# ==========================================
# UPDATE DELIVERY STATUS
# ==========================================

@tracking_bp.route(
    "/delivery-status/<int:delivery_id>",
    methods=["POST"]
)
@role_required("volunteer")
def update_status(delivery_id):

    delivery = db.session.execute(
        db.select(Delivery)
        .where(Delivery.id == delivery_id)
        .with_for_update()
    ).scalar_one_or_none()

    if delivery is None:
        abort(404)

    if delivery.volunteer_id != current_user.id:
        abort(403)

    new_status = request.form.get("status", "")

    transitions = {
        "assigned": "picked_up",
        "picked_up": "in_transit",
        "in_transit": "awaiting_confirmation"
    }

    if transitions.get(delivery.status) != new_status:

        db.session.rollback()

        flash(
            "Invalid delivery status change.",
            "danger"
        )

        return redirect(
            url_for("tracking.volunteer_deliveries")
        )

    if delivery.donation.expiry_time <= current_time():

        db.session.rollback()

        flash(
            "Food collection deadline has passed. "
            "Contact the NGO before proceeding.",
            "danger"
        )

        return redirect(
            url_for("tracking.volunteer_deliveries")
        )

    delivery.status = new_status

    delivery.donation.status = new_status

    if new_status == "picked_up":

        delivery.picked_up_at = utc_now()

    message = (
        f"{delivery.donation.food_name}: "
        f"{new_status.replace('_', ' ').title()}"
    )

    recipients = [
        delivery.ngo_id,
        delivery.donation.donor_id
    ]

    for user_id in recipients:

        add_notification(user_id, message)

    db.session.commit()

    for user_id in recipients:

        send_live_notification(
            user_id,
            message
        )

    socketio.emit(
        "delivery_status",
        {"status": new_status},
        to=f"delivery_{delivery.id}"
    )

    flash(
        "Delivery status updated.",
        "success"
    )

    return redirect(
        url_for("tracking.volunteer_deliveries")
    )


# ==========================================
# NGO CONFIRMS FOOD RECEIPT
# ==========================================

@tracking_bp.route(
    "/confirm-delivery/<int:delivery_id>",
    methods=["POST"]
)
@role_required("ngo")
def confirm_delivery(delivery_id):

    if not current_user.is_verified:
        abort(403)

    delivery = db.session.execute(
        db.select(Delivery)
        .where(Delivery.id == delivery_id)
        .with_for_update()
    ).scalar_one_or_none()

    if delivery is None:
        abort(404)

    if delivery.ngo_id != current_user.id:
        abort(403)

    if delivery.status != "awaiting_confirmation":

        db.session.rollback()

        flash(
            "The volunteer has not reported arrival.",
            "warning"
        )

        return redirect(
            url_for("tracking.manage_deliveries")
        )

    if delivery.donation.expiry_time <= current_time():

        db.session.rollback()

        flash(
            "Food deadline has passed. "
            "Do not distribute potentially unsafe food.",
            "danger"
        )

        return redirect(
            url_for("tracking.manage_deliveries")
        )

    if request.form.get("received") != "yes":

        db.session.rollback()

        flash(
            "Please confirm receipt and safety review.",
            "warning"
        )

        return redirect(
            url_for("tracking.manage_deliveries")
        )

    delivery.status = "delivered"

    delivery.delivered_at = utc_now()

    delivery.donation.status = "delivered"

    message = (
        f"{delivery.donation.food_name} "
        "has been received by the NGO."
    )

    recipients = [
        delivery.volunteer_id,
        delivery.donation.donor_id
    ]

    for user_id in recipients:

        add_notification(user_id, message)

    db.session.commit()

    for user_id in recipients:

        send_live_notification(
            user_id,
            message
        )

    socketio.emit(
        "delivery_status",
        {"status": "delivered"},
        to=f"delivery_{delivery.id}"
    )

    flash(
        "Food delivery completed successfully!",
        "success"
    )

    return redirect(
        url_for("tracking.manage_deliveries")
    )


# ==========================================
# DELIVERY ACCESS CONTROL
# ==========================================

def can_track(delivery):

    if not current_user.is_authenticated:
        return False

    return (
        current_user.role == "admin"
        or current_user.id == delivery.volunteer_id
        or current_user.id == delivery.ngo_id
        or current_user.id == delivery.donation.donor_id
    )


# ==========================================
# LIVE TRACKING PAGE
# ==========================================

@tracking_bp.route("/track/<int:delivery_id>")
@login_required
def track_delivery(delivery_id):

    delivery = db.get_or_404(
        Delivery,
        delivery_id
    )

    if not can_track(delivery):
        abort(403)

    return render_template(
        "tracking.html",
        delivery=delivery
    )


# ==========================================
# NOTIFICATION PAGE
# ==========================================

@tracking_bp.route("/notifications")
@login_required
def notifications():

    records = Notification.query.filter_by(
        user_id=current_user.id
    ).order_by(
        Notification.id.desc()
    ).limit(100).all()

    return render_template(
        "notifications.html",
        notifications=records
    )


@tracking_bp.route(
    "/notifications/read",
    methods=["POST"]
)
@login_required
def mark_notifications_read():

    Notification.query.filter_by(
        user_id=current_user.id,
        is_read=False
    ).update({
        "is_read": True
    })

    db.session.commit()

    return redirect(
        url_for("tracking.notifications")
    )


# ==========================================
# SOCKET.IO AUTHENTICATION
# ==========================================

@socketio.on("connect")
def socket_connect():

    if not current_user.is_authenticated:
        return False

    join_room(
        f"user_{current_user.id}"
    )


# ==========================================
# JOIN DELIVERY TRACKING ROOM
# ==========================================

@socketio.on("join_delivery")
def join_delivery(data):

    if not isinstance(data, dict):
        return

    if not current_user.is_authenticated:
        return

    try:

        delivery_id = int(
            data.get("delivery_id")
        )

    except (ValueError, TypeError):

        return

    delivery = db.session.get(
        Delivery,
        delivery_id
    )

    if delivery is None or not can_track(delivery):
        return

    join_room(
        f"delivery_{delivery.id}"
    )

    emit(
        "delivery_status",
        {"status": delivery.status}
    )

    if (
        delivery.current_latitude is not None
        and delivery.current_longitude is not None
    ):

        emit(
            "location_update",
            {
                "latitude": delivery.current_latitude,
                "longitude": delivery.current_longitude
            }
        )


# ==========================================
# LIVE GPS LOCATION UPDATES
# ==========================================

@socketio.on("update_location")
def update_location(data):

    if not isinstance(data, dict):
        return

    if not current_user.is_authenticated:
        return

    if current_user.role != "volunteer":
        return

    try:

        delivery_id = int(
            data.get("delivery_id")
        )

    except (TypeError, ValueError):

        return

    delivery = db.session.execute(
        db.select(Delivery)
        .where(Delivery.id == delivery_id)
        .with_for_update()
    ).scalar_one_or_none()

    if delivery is None:
        return

    if delivery.volunteer_id != current_user.id:
        return

    if delivery.status not in [
        "assigned",
        "picked_up",
        "in_transit"
    ]:
        return

    if delivery.donation.expiry_time <= current_time():
        return

    coordinates = valid_coordinates(
        data.get("latitude"),
        data.get("longitude")
    )

    if coordinates is None:
        return

    now = utc_now()

    if delivery.last_location_update is not None:

        elapsed = (
            now - delivery.last_location_update
        ).total_seconds()

        if elapsed < 3:
            return

    delivery.current_latitude = coordinates[0]

    delivery.current_longitude = coordinates[1]

    delivery.last_location_update = now

    db.session.commit()

    socketio.emit(
        "location_update",
        {
            "latitude": coordinates[0],
            "longitude": coordinates[1]
        },
        to=f"delivery_{delivery.id}"
    )
