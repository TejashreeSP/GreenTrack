
from datetime import datetime, timezone
from flask_login import UserMixin
from sqlalchemy import CheckConstraint
from extensions import db


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="staff")

    created_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc)
    )

    projects = db.relationship("Project", back_populates="creator")
    activities = db.relationship("Activity", back_populates="user")


class Project(db.Model):
    __tablename__ = "projects"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text)
    location = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(100), nullable=False)

    target = db.Column(db.Integer, nullable=False)
    achieved = db.Column(db.Integer, nullable=False, default=0)

    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date)
    status = db.Column(db.String(30), default="Active")

    created_by = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc)
    )

    creator = db.relationship("User", back_populates="projects")

    activities = db.relationship(
        "Activity",
        back_populates="project",
        cascade="all, delete-orphan"
    )

    __table_args__ = (
        CheckConstraint("target > 0"),
        CheckConstraint("achieved >= 0"),
    )

    @property
    def progress(self):
        return round(self.achieved / self.target * 100, 2)

    @property
    def remaining(self):
        return max(self.target - self.achieved, 0)


class Activity(db.Model):
    __tablename__ = "activities"

    id = db.Column(db.Integer, primary_key=True)

    project_id = db.Column(
        db.Integer,
        db.ForeignKey("projects.id"),
        nullable=False
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    activity_name = db.Column(db.String(150), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=0)
    description = db.Column(db.Text)
    activity_date = db.Column(db.Date, nullable=False)

    created_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc)
    )

    project = db.relationship("Project", back_populates="activities")
    user = db.relationship("User", back_populates="activities")

    __table_args__ = (
        CheckConstraint("quantity >= 0"),
    )


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    project_id = db.Column(
        db.Integer,
        db.ForeignKey("projects.id"),
        nullable=True
    )

    action = db.Column(db.String(100), nullable=False)
    details = db.Column(db.Text)

    timestamp = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc)
    )
