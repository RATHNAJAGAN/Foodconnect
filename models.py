
from datetime import datetime, timezone

from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

db = SQLAlchemy()


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ==========================================
# USER MODEL
# ==========================================

class User(UserMixin, db.Model):

    __tablename__ = "users"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    name = db.Column(
        db.String(100),
        nullable=False
    )

    email = db.Column(
        db.String(150),
        unique=True,
        nullable=False
    )

    phone = db.Column(
        db.String(20),
        nullable=False
    )

    password_hash = db.Column(
        db.String(255),
        nullable=False
    )

    role = db.Column(
        db.String(20),
        nullable=False,
        default="donor"
    )

    address = db.Column(
        db.String(255),
        nullable=False
    )

    is_verified = db.Column(
        db.Boolean,
        default=False,
        nullable=False
    )

    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)

    created_at = db.Column(
        db.DateTime,
        default=utc_now
    )

    def set_password(self, password):

        self.password_hash = generate_password_hash(
            password
        )

    def check_password(self, password):

        return check_password_hash(
            self.password_hash,
            password
        )


# ==========================================
# DONATION MODEL
# ==========================================

class Donation(db.Model):

    __tablename__ = "donations"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    donor_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    ngo_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=True
    )

    food_name = db.Column(
        db.String(150),
        nullable=False
    )

    food_type = db.Column(
        db.String(30),
        nullable=False
    )

    description = db.Column(
        db.Text,
        nullable=False
    )

    quantity = db.Column(
        db.Integer,
        nullable=False
    )

    preparation_time = db.Column(
        db.DateTime,
        nullable=False
    )

    expiry_time = db.Column(
        db.DateTime,
        nullable=False
    )

    pickup_address = db.Column(
        db.String(255),
        nullable=False
    )

    storage_condition = db.Column(
        db.String(150),
        nullable=False
    )

    allergens = db.Column(
        db.String(255),
        nullable=False
    )

    image = db.Column(
        db.String(255)
    )

    status = db.Column(
        db.String(30),
        default="available",
        nullable=False
    )

    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)

    created_at = db.Column(
        db.DateTime,
        default=utc_now
    )

    donor = db.relationship(
        "User",
        foreign_keys=[donor_id]
    )

    ngo = db.relationship(
        "User",
        foreign_keys=[ngo_id]
    )


# ==========================================
# DELIVERY MODEL
# ==========================================

class Delivery(db.Model):

    __tablename__ = "deliveries"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    donation_id = db.Column(
        db.Integer,
        db.ForeignKey("donations.id"),
        nullable=False,
        unique=True
    )

    volunteer_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    ngo_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    status = db.Column(
        db.String(30),
        default="assigned",
        nullable=False
    )

    current_latitude = db.Column(db.Float)

    current_longitude = db.Column(db.Float)

    assigned_at = db.Column(
        db.DateTime,
        default=utc_now
    )

    picked_up_at = db.Column(db.DateTime)

    delivered_at = db.Column(db.DateTime)

    last_location_update = db.Column(db.DateTime)

    donation = db.relationship(
        "Donation",
        backref=db.backref(
            "delivery",
            uselist=False
        )
    )

    volunteer = db.relationship(
        "User",
        foreign_keys=[volunteer_id]
    )

    ngo = db.relationship(
        "User",
        foreign_keys=[ngo_id]
    )


# ==========================================
# NOTIFICATION MODEL
# ==========================================

class Notification(db.Model):

    __tablename__ = "notifications"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    message = db.Column(
        db.String(500),
        nullable=False
    )

    is_read = db.Column(
        db.Boolean,
        default=False,
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=utc_now
    )
