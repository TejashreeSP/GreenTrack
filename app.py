
from flask import (
    Flask, jsonify, render_template,
    request, redirect, url_for, flash
)
from flask_login import (
    login_user, logout_user, login_required, current_user
)
from werkzeug.security import (
    check_password_hash, generate_password_hash
)
from flask_wtf.csrf import generate_csrf
from config import Config
from extensions import db, login_manager, csrf
from functools import wraps
from datetime import date
import os


# ==================================================
# APPLICATION CONFIGURATION
# ==================================================

app = Flask(__name__)
app.config.from_object(Config)

os.makedirs(app.instance_path, exist_ok=True)

db.init_app(app)

login_manager.init_app(app)
login_manager.login_view = "login"

csrf.init_app(app)

from models import User, Project, Activity, AuditLog


# ==================================================
# USER SESSION MANAGEMENT
# ==================================================

@login_manager.user_loader
def load_user(user_id):
    try:
        return db.session.get(User, int(user_id))
    except (ValueError, TypeError):
        return None


# ==================================================
# ADMIN ACCESS CONTROL
# ==================================================

def admin_required(view_function):

    @wraps(view_function)
    @login_required
    def wrapped_view(*args, **kwargs):

        if current_user.role != "admin":
            flash(
                "You are not authorized to access this page.",
                "danger"
            )
            return redirect(url_for("dashboard"))

        return view_function(*args, **kwargs)

    return wrapped_view


# ==================================================
# AUDIT LOG HELPER
# ==================================================

def record_audit(action, details, project_id=None):

    audit = AuditLog(
        user_id=current_user.id,
        project_id=project_id,
        action=action,
        details=details
    )

    db.session.add(audit)


# ==================================================
# PROJECT FORM VALIDATION
# ==================================================

def get_project_form_data():

    name = request.form.get("name", "").strip()
    location = request.form.get("location", "").strip()
    category = request.form.get("category", "").strip()
    description = request.form.get("description", "").strip()

    if not name or not location or not category:
        raise ValueError(
            "Project name, location and category are required."
        )

    if len(name) > 150 or len(location) > 200:
        raise ValueError("Project name or location is too long.")

    if len(category) > 100:
        raise ValueError("Project category is too long.")

    if len(description) > 10000:
        raise ValueError("Description is too long.")

    try:
        target = int(request.form.get("target", ""))
        achieved = int(request.form.get("achieved", ""))
    except (ValueError, TypeError):
        raise ValueError("Target and achieved must be valid numbers.")

    if target <= 0:
        raise ValueError("Target must be greater than zero.")

    if achieved < 0 or achieved > target:
        raise ValueError(
            "Achieved must be between zero and the target."
        )

    try:
        start_date = date.fromisoformat(
            request.form.get("start_date", "")
        )

        end_date_value = request.form.get("end_date", "").strip()

        end_date = (
            date.fromisoformat(end_date_value)
            if end_date_value else None
        )

    except (ValueError, TypeError):
        raise ValueError("Please enter valid project dates.")

    if end_date and end_date < start_date:
        raise ValueError("End date cannot be before start date.")

    return {
        "name": name,
        "location": location,
        "category": category,
        "description": description,
        "target": target,
        "achieved": achieved,
        "start_date": start_date,
        "end_date": end_date,
        "status": "Completed" if achieved == target else "Active"
    }


# ==================================================
# ACTIVITY FORM VALIDATION
# ==================================================

def get_activity_form_data():

    try:
        project_id = int(request.form.get("project_id", ""))
        quantity = int(request.form.get("quantity", ""))

        activity_date = date.fromisoformat(
            request.form.get("activity_date", "")
        )

    except (ValueError, TypeError):
        raise ValueError(
            "Please enter a valid project, quantity and activity date."
        )

    activity_name = request.form.get(
        "activity_name", ""
    ).strip()

    description = request.form.get(
        "description", ""
    ).strip()

    if not activity_name:
        raise ValueError("Activity name is required.")

    if len(activity_name) > 150:
        raise ValueError("Activity name is too long.")

    if quantity <= 0:
        raise ValueError("Quantity must be greater than zero.")

    if len(description) > 10000:
        raise ValueError("Description is too long.")

    project = db.session.get(Project, project_id)

    if project is None:
        raise ValueError("Please select a valid project.")

    return {
        "project": project,
        "activity_name": activity_name,
        "quantity": quantity,
        "activity_date": activity_date,
        "description": description
    }


# ==================================================
# UPDATE PROJECT STATUS
# ==================================================

def update_project_status(project):

    if project.achieved >= project.target:
        project.status = "Completed"
    else:
        project.status = "Active"


# ==================================================
# HOME PAGE
# ==================================================

@app.route("/")
def home():

    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    return redirect(url_for("login"))


# ==================================================
# LOGIN
# ==================================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        user = User.query.filter_by(email=email).first()

        if (
            user
            and check_password_hash(user.password_hash, password)
        ):
            login_user(user)

            flash("Welcome to GreenTrack!", "success")

            return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "danger")

    return render_template("login.html")


# ==================================================
# DASHBOARD
# ==================================================

@app.route("/dashboard")
@login_required
def dashboard():

    total_projects = Project.query.count()

    active_projects = Project.query.filter_by(
        status="Active"
    ).count()

    completed_projects = Project.query.filter_by(
        status="Completed"
    ).count()

    total_target = db.session.query(
        db.func.coalesce(db.func.sum(Project.target), 0)
    ).scalar()

    total_achieved = db.session.query(
        db.func.coalesce(db.func.sum(Project.achieved), 0)
    ).scalar()

    overall_progress = (
        round((total_achieved / total_target) * 100, 2)
        if total_target else 0
    )

    chart_projects = Project.query.order_by(
        Project.name.asc()
    ).all()

    project_chart_labels = [
        project.name for project in chart_projects
    ]

    project_target_data = [
        project.target for project in chart_projects
    ]

    project_achieved_data = [
        project.achieved for project in chart_projects
    ]

    remaining_target = max(
        total_target - total_achieved, 0
    )

    today = date.today()

    month_keys = []
    monthly_activity_labels = []

    for offset in range(11, -1, -1):

        month_index = (
            today.year * 12 + (today.month - 1) - offset
        )

        year = month_index // 12
        month = month_index % 12 + 1

        month_keys.append(f"{year:04d}-{month:02d}")

        monthly_activity_labels.append(
            date(year, month, 1).strftime("%b %Y")
        )

    monthly_totals = {
        key: 0 for key in month_keys
    }

    first_month_date = date(
        int(month_keys[0][:4]),
        int(month_keys[0][5:7]),
        1
    )

    recent_activities = Activity.query.filter(
        Activity.activity_date >= first_month_date
    ).all()

    for activity in recent_activities:

        key = activity.activity_date.strftime("%Y-%m")

        if key in monthly_totals:
            monthly_totals[key] += activity.quantity

    monthly_activity_data = [
        monthly_totals[key] for key in month_keys
    ]

    return render_template(
        "dashboard.html",
        total_projects=total_projects,
        active_projects=active_projects,
        completed_projects=completed_projects,
        total_target=total_target,
        total_achieved=total_achieved,
        overall_progress=overall_progress,
        remaining_target=remaining_target,
        project_chart_labels=project_chart_labels,
        project_target_data=project_target_data,
        project_achieved_data=project_achieved_data,
        monthly_activity_labels=monthly_activity_labels,
        monthly_activity_data=monthly_activity_data
    )


# ==================================================
# VIEW ALL PROJECTS
# ==================================================

@app.route("/projects")
@login_required
def projects():

    all_projects = Project.query.order_by(
        Project.created_at.desc()
    ).all()

    return render_template(
        "projects.html",
        projects=all_projects
    )


# ==================================================
# ADD NEW PROJECT - ADMIN ONLY
# ==================================================

@app.route("/projects/new", methods=["GET", "POST"])
@admin_required
def add_project():

    if request.method == "POST":

        try:
            data = get_project_form_data()

            project = Project(
                **data,
                created_by=current_user.id
            )

            db.session.add(project)
            db.session.flush()

            record_audit(
                "Project Created",
                f"Created project: {project.name}",
                project.id
            )

            db.session.commit()

            flash("Project created successfully!", "success")

            return redirect(url_for("projects"))

        except ValueError as error:
            db.session.rollback()
            flash(str(error), "danger")

        except Exception:
            db.session.rollback()
            app.logger.exception("Project creation failed")
            flash(
                "Unable to create project. Please try again.",
                "danger"
            )

    return render_template(
        "project_form.html",
        project=None
    )


# ==================================================
# EDIT PROJECT - ADMIN ONLY
# ==================================================

@app.route(
    "/projects/<int:project_id>/edit",
    methods=["GET", "POST"]
)
@admin_required
def edit_project(project_id):

    project = db.get_or_404(Project, project_id)

    if request.method == "POST":

        try:
            data = get_project_form_data()

            old_achieved = project.achieved
            old_target = project.target

            for field, value in data.items():
                setattr(project, field, value)

            record_audit(
                "Project Updated",
                (
                    f"Updated {project.name}. "
                    f"Target: {old_target} -> {project.target}. "
                    f"Achieved: {old_achieved} -> {project.achieved}."
                ),
                project.id
            )

            db.session.commit()

            flash("Project updated successfully!", "success")

            return redirect(url_for("projects"))

        except ValueError as error:
            db.session.rollback()
            flash(str(error), "danger")

        except Exception:
            db.session.rollback()
            app.logger.exception("Project update failed")
            flash(
                "Unable to update project. Please try again.",
                "danger"
            )

    return render_template(
        "project_form.html",
        project=project
    )


# ==================================================
# DELETE PROJECT - ADMIN ONLY
# ==================================================

@app.route(
    "/projects/<int:project_id>/delete",
    methods=["POST"]
)
@admin_required
def delete_project(project_id):

    project = db.get_or_404(Project, project_id)

    try:
        project_name = project.name

        AuditLog.query.filter_by(
            project_id=project.id
        ).update({"project_id": None})

        record_audit(
            "Project Deleted",
            f"Deleted project: {project_name}"
        )

        db.session.delete(project)
        db.session.commit()

        flash(
            f"{project_name} deleted successfully.",
            "success"
        )

    except Exception:
        db.session.rollback()
        app.logger.exception("Project deletion failed")
        flash(
            "Unable to delete project. Please try again.",
            "danger"
        )

    return redirect(url_for("projects"))


# ==================================================
# VIEW ACTIVITIES
# ==================================================

@app.route("/activities")
@login_required
def activities():

    if current_user.role == "admin":

        all_activities = (
            Activity.query
            .order_by(Activity.activity_date.desc())
            .all()
        )

    else:

        all_activities = (
            Activity.query
            .filter_by(user_id=current_user.id)
            .order_by(Activity.activity_date.desc())
            .all()
        )

    return render_template(
        "activities.html",
        activities=all_activities
    )


# ==================================================
# ADD ACTIVITY
# ==================================================

@app.route("/activities/new", methods=["GET", "POST"])
@login_required
def add_activity():

    projects_list = Project.query.order_by(
        Project.name.asc()
    ).all()

    if not projects_list:
        flash(
            "Please ask an Admin to create a project first.",
            "warning"
        )
        return redirect(url_for("projects"))

    if request.method == "POST":

        try:
            data = get_activity_form_data()
            project = data["project"]

            activity = Activity(
                project_id=project.id,
                user_id=current_user.id,
                activity_name=data["activity_name"],
                quantity=data["quantity"],
                activity_date=data["activity_date"],
                description=data["description"]
            )

            project.achieved += activity.quantity
            update_project_status(project)

            db.session.add(activity)
            db.session.flush()

            record_audit(
                "Activity Created",
                (
                    f"Added {activity.activity_name}: "
                    f"{activity.quantity} for project {project.name}."
                ),
                project.id
            )

            db.session.commit()

            flash("Activity added successfully!", "success")
            return redirect(url_for("activities"))

        except ValueError as error:
            db.session.rollback()
            flash(str(error), "danger")

        except Exception:
            db.session.rollback()
            app.logger.exception("Activity creation failed")
            flash(
                "Unable to add activity. Please try again.",
                "danger"
            )

    return render_template(
        "activity_form.html",
        activity=None,
        projects=projects_list,
        today=date.today().isoformat()
    )


# ==================================================
# EDIT ACTIVITY
# ==================================================

@app.route(
    "/activities/<int:activity_id>/edit",
    methods=["GET", "POST"]
)
@login_required
def edit_activity(activity_id):

    activity = db.get_or_404(Activity, activity_id)

    if (
        current_user.role != "admin"
        and activity.user_id != current_user.id
    ):
        flash(
            "You are not authorized to edit this activity.",
            "danger"
        )
        return redirect(url_for("activities"))

    projects_list = Project.query.order_by(
        Project.name.asc()
    ).all()

    if request.method == "POST":

        try:
            data = get_activity_form_data()

            old_project = activity.project
            new_project = data["project"]
            old_quantity = activity.quantity

            old_project.achieved = max(
                0,
                old_project.achieved - old_quantity
            )

            new_project.achieved += data["quantity"]

            activity.project_id = new_project.id
            activity.activity_name = data["activity_name"]
            activity.quantity = data["quantity"]
            activity.activity_date = data["activity_date"]
            activity.description = data["description"]

            update_project_status(old_project)

            if new_project.id != old_project.id:
                update_project_status(new_project)

            record_audit(
                "Activity Updated",
                (
                    f"Updated activity {activity.activity_name}. "
                    f"Quantity: {old_quantity} -> "
                    f"{activity.quantity}."
                ),
                new_project.id
            )

            db.session.commit()

            flash("Activity updated successfully!", "success")
            return redirect(url_for("activities"))

        except ValueError as error:
            db.session.rollback()
            flash(str(error), "danger")

        except Exception:
            db.session.rollback()
            app.logger.exception("Activity update failed")
            flash(
                "Unable to update activity. Please try again.",
                "danger"
            )

    return render_template(
        "activity_form.html",
        activity=activity,
        projects=projects_list,
        today=date.today().isoformat()
    )


# ==================================================
# DELETE ACTIVITY
# ==================================================

@app.route(
    "/activities/<int:activity_id>/delete",
    methods=["POST"]
)
@login_required
def delete_activity(activity_id):

    activity = db.get_or_404(Activity, activity_id)

    if (
        current_user.role != "admin"
        and activity.user_id != current_user.id
    ):
        flash(
            "You are not authorized to delete this activity.",
            "danger"
        )
        return redirect(url_for("activities"))

    try:
        project = activity.project

        project.achieved = max(
            0,
            project.achieved - activity.quantity
        )

        update_project_status(project)

        record_audit(
            "Activity Deleted",
            (
                f"Deleted activity {activity.activity_name}, "
                f"quantity {activity.quantity}, "
                f"from project {project.name}."
            ),
            project.id
        )

        db.session.delete(activity)
        db.session.commit()

        flash("Activity deleted successfully!", "success")

    except Exception:
        db.session.rollback()
        app.logger.exception("Activity deletion failed")
        flash(
            "Unable to delete activity. Please try again.",
            "danger"
        )

    return redirect(url_for("activities"))


# ==================================================
# ADMIN USER MANAGEMENT
# ==================================================

@app.route("/admin")
@admin_required
def admin():

    users = User.query.order_by(
        User.created_at.asc()
    ).all()

    return render_template(
        "users.html",
        users=users
    )


# ==================================================
# AUDIT HISTORY - ADMIN ONLY
# ==================================================

@app.route("/admin/audit-logs")
@admin_required
def audit_history():

    try:
        records = (
            db.session.query(
                AuditLog,
                User.name.label("user_name"),
                Project.name.label("project_name")
            )
            .outerjoin(
                User,
                AuditLog.user_id == User.id
            )
            .outerjoin(
                Project,
                AuditLog.project_id == Project.id
            )
            .order_by(
                AuditLog.timestamp.desc()
            )
            .all()
        )

        print("===================================")
        print("AUDIT HISTORY PAGE OPENED")
        print("AUDIT LOGS FOUND:", len(records))
        print("===================================")

        audit_logs = []

        for log, user_name, project_name in records:

            audit_logs.append({
                "id": log.id,
                "user_name": user_name or "Unknown User",
                "action": log.action or "Unknown Action",
                "project_name": project_name or "N/A",
                "details": log.details or "No details available",
                "timestamp": log.timestamp
            })

        return render_template(
            "audit_logs.html",
            audit_logs=audit_logs
        )

    except Exception as error:

        db.session.rollback()

        app.logger.exception(
            "Unable to load Audit History"
        )

        return (
            f"<h2>Unable to load Audit History</h2>"
            f"<p>{str(error)}</p>",
            500
        )


# ==================================================
# ADD NEW USER - ADMIN ONLY
# ==================================================

@app.route("/admin/users/new", methods=["GET", "POST"])
@admin_required
def add_user():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "").strip().lower()

        if not name or not email or not password:
            flash("All fields are required.", "danger")

        elif len(name) > 100 or len(email) > 120:
            flash("Name or email is too long.", "danger")

        elif "@" not in email:
            flash("Enter a valid email address.", "danger")

        elif len(password) < 8:
            flash(
                "Password must contain at least 8 characters.",
                "danger"
            )

        elif role not in ["admin", "staff"]:
            flash("Select a valid user role.", "danger")

        elif User.query.filter_by(email=email).first():
            flash("This email is already registered.", "danger")

        else:

            try:
                user = User(
                    name=name,
                    email=email,
                    password_hash=generate_password_hash(password),
                    role=role
                )

                db.session.add(user)

                record_audit(
                    "User Created",
                    f"Created {role} account for {name} ({email})."
                )

                db.session.commit()

                flash("User created successfully!", "success")
                return redirect(url_for("admin"))

            except Exception:
                db.session.rollback()
                app.logger.exception("User creation failed")
                flash("Unable to create user.", "danger")

    return render_template(
        "user_form.html",
        user=None
    )


# ==================================================
# EDIT USER - ADMIN ONLY
# ==================================================

@app.route(
    "/admin/users/<int:user_id>/edit",
    methods=["GET", "POST"]
)
@admin_required
def edit_user(user_id):

    user = db.get_or_404(User, user_id)

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "").strip().lower()

        if not name or not email:
            flash("Name and email are required.", "danger")

        elif len(name) > 100 or len(email) > 120:
            flash("Name or email is too long.", "danger")

        elif "@" not in email:
            flash("Enter a valid email address.", "danger")

        elif role not in ["admin", "staff"]:
            flash("Select a valid role.", "danger")

        elif User.query.filter(
            User.email == email,
            User.id != user.id
        ).first():
            flash("This email is already registered.", "danger")

        elif password and len(password) < 8:
            flash(
                "New password must contain at least 8 characters.",
                "danger"
            )

        elif (
            user.role == "admin"
            and role != "admin"
            and User.query.filter_by(role="admin").count() <= 1
        ):
            flash(
                "You cannot remove the last Admin account.",
                "danger"
            )

        elif user.id == current_user.id and role != "admin":
            flash(
                "You cannot change your own role to Staff.",
                "danger"
            )

        else:

            try:
                old_name = user.name
                old_role = user.role

                user.name = name
                user.email = email
                user.role = role

                if password:
                    user.password_hash = generate_password_hash(password)

                record_audit(
                    "User Updated",
                    (
                        f"Updated account for {old_name}. "
                        f"Role: {old_role} -> {role}."
                    )
                )

                db.session.commit()

                flash("User updated successfully!", "success")
                return redirect(url_for("admin"))

            except Exception:
                db.session.rollback()
                app.logger.exception("User update failed")
                flash("Unable to update user.", "danger")

    return render_template(
        "user_form.html",
        user=user
    )


# ==================================================
# DELETE USER - ADMIN ONLY
# ==================================================

@app.route(
    "/admin/users/<int:user_id>/delete",
    methods=["POST"]
)
@admin_required
def delete_user(user_id):

    user = db.get_or_404(User, user_id)

    if user.id == current_user.id:
        flash(
            "You cannot delete your own account.",
            "danger"
        )
        return redirect(url_for("admin"))

    if (
        user.role == "admin"
        and User.query.filter_by(role="admin").count() <= 1
    ):
        flash(
            "You cannot delete the last Admin account.",
            "danger"
        )
        return redirect(url_for("admin"))

    has_projects = Project.query.filter_by(
        created_by=user.id
    ).first()

    has_activities = Activity.query.filter_by(
        user_id=user.id
    ).first()

    has_audit_logs = AuditLog.query.filter_by(
        user_id=user.id
    ).first()

    if has_projects or has_activities or has_audit_logs:
        flash(
            "This user has associated project, activity or audit records. "
            "Change the user's role instead of deleting the account.",
            "warning"
        )
        return redirect(url_for("admin"))

    try:
        deleted_name = user.name
        deleted_email = user.email

        record_audit(
            "User Deleted",
            f"Deleted user account: {deleted_name} ({deleted_email})."
        )

        db.session.delete(user)
        db.session.commit()

        flash("User deleted successfully!", "success")

    except Exception:
        db.session.rollback()
        app.logger.exception("User deletion failed")
        flash("Unable to delete user.", "danger")

    return redirect(url_for("admin"))


# ==================================================
# REST API - JSON HELPERS
# ==================================================

def api_project_json(project):

    return {
        "id": project.id,
        "name": project.name,
        "description": project.description,
        "location": project.location,
        "category": project.category,
        "target": project.target,
        "achieved": project.achieved,
        "remaining": project.remaining,
        "progress": project.progress,
        "start_date": project.start_date.isoformat(),
        "end_date": (
            project.end_date.isoformat()
            if project.end_date else None
        ),
        "status": project.status,
        "created_by": project.created_by
    }


def api_activity_json(activity):

    return {
        "id": activity.id,
        "project_id": activity.project_id,
        "project_name": activity.project.name,
        "user_id": activity.user_id,
        "activity_name": activity.activity_name,
        "quantity": activity.quantity,
        "description": activity.description,
        "activity_date": activity.activity_date.isoformat()
    }


# ==================================================
# REST API - CSRF TOKEN
# ==================================================

@app.route("/api/csrf-token", methods=["GET"])
@login_required
def api_csrf_token():

    return jsonify({
        "csrf_token": generate_csrf()
    }), 200


# ==================================================
# REST API - GET ALL PROJECTS
# ==================================================

@app.route("/api/projects", methods=["GET"])
@login_required
def api_get_projects():

    projects_list = Project.query.order_by(
        Project.created_at.desc()
    ).all()

    return jsonify({
        "success": True,
        "count": len(projects_list),
        "projects": [
            api_project_json(project)
            for project in projects_list
        ]
    }), 200


# ==================================================
# REST API - GET ONE PROJECT
# ==================================================

@app.route("/api/projects/<int:project_id>", methods=["GET"])
@login_required
def api_get_project(project_id):

    project = db.session.get(Project, project_id)

    if project is None:
        return jsonify({
            "success": False,
            "message": "Project not found."
        }), 404

    return jsonify({
        "success": True,
        "project": api_project_json(project)
    }), 200


# ==================================================
# REST API - CREATE PROJECT (ADMIN ONLY)
# ==================================================

@app.route("/api/projects", methods=["POST"])
@login_required
def api_create_project():

    if current_user.role != "admin":
        return jsonify({
            "success": False,
            "message": "Admin permission required."
        }), 403

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "message": "Please send valid JSON data."
        }), 400

    try:
        name = str(data.get("name", "")).strip()
        location = str(data.get("location", "")).strip()
        category = str(data.get("category", "")).strip()
        description = str(data.get("description", "")).strip()

        if not name or not location or not category:
            raise ValueError(
                "Name, location and category are required."
            )

        if len(name) > 150 or len(location) > 200:
            raise ValueError("Name or location is too long.")

        if len(category) > 100 or len(description) > 10000:
            raise ValueError("Category or description is too long.")

        target = int(data.get("target"))
        achieved = int(data.get("achieved", 0))

        if target <= 0:
            raise ValueError("Target must be greater than zero.")

        if achieved < 0 or achieved > target:
            raise ValueError(
                "Achieved must be between zero and target."
            )

        start_date = date.fromisoformat(
            data.get("start_date", "")
        )

        end_date_value = data.get("end_date")
        end_date = (
            date.fromisoformat(end_date_value)
            if end_date_value else None
        )

        if end_date and end_date < start_date:
            raise ValueError(
                "End date cannot be before start date."
            )

        project = Project(
            name=name,
            location=location,
            category=category,
            description=description,
            target=target,
            achieved=achieved,
            start_date=start_date,
            end_date=end_date,
            status="Completed" if achieved == target else "Active",
            created_by=current_user.id
        )

        db.session.add(project)
        db.session.flush()

        record_audit(
            "Project Created",
            f"Created project through API: {project.name}",
            project.id
        )

        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Project created successfully.",
            "project": api_project_json(project)
        }), 201

    except (ValueError, TypeError) as error:
        db.session.rollback()

        return jsonify({
            "success": False,
            "message": str(error)
        }), 400

    except Exception:
        db.session.rollback()
        app.logger.exception("API project creation failed")

        return jsonify({
            "success": False,
            "message": "Unable to create project."
        }), 500


# ==================================================
# REST API - UPDATE PROJECT (ADMIN ONLY)
# ==================================================

@app.route(
    "/api/projects/<int:project_id>",
    methods=["PUT"]
)
@login_required
def api_update_project(project_id):

    if current_user.role != "admin":
        return jsonify({
            "success": False,
            "message": "Admin permission required."
        }), 403

    project = db.session.get(Project, project_id)

    if project is None:
        return jsonify({
            "success": False,
            "message": "Project not found."
        }), 404

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "message": "Please send valid JSON data."
        }), 400

    try:
        name = str(data.get("name", project.name)).strip()
        location = str(data.get("location", project.location)).strip()
        category = str(data.get("category", project.category)).strip()
        description = str(
            data.get("description", project.description or "")
        ).strip()

        target = int(data.get("target", project.target))
        achieved = int(data.get("achieved", project.achieved))

        start_date = date.fromisoformat(
            data.get("start_date", project.start_date.isoformat())
        )

        end_date_value = data.get(
            "end_date",
            project.end_date.isoformat() if project.end_date else None
        )

        end_date = (
            date.fromisoformat(end_date_value)
            if end_date_value else None
        )

        if not name or not location or not category:
            raise ValueError(
                "Name, location and category are required."
            )

        if len(name) > 150 or len(location) > 200:
            raise ValueError("Name or location is too long.")

        if len(category) > 100 or len(description) > 10000:
            raise ValueError("Category or description is too long.")

        if target <= 0:
            raise ValueError("Target must be greater than zero.")

        if achieved < 0 or achieved > target:
            raise ValueError(
                "Achieved must be between zero and target."
            )

        if end_date and end_date < start_date:
            raise ValueError(
                "End date cannot be before start date."
            )

        old_target = project.target
        old_achieved = project.achieved

        project.name = name
        project.location = location
        project.category = category
        project.description = description
        project.target = target
        project.achieved = achieved
        project.start_date = start_date
        project.end_date = end_date

        update_project_status(project)

        record_audit(
            "Project Updated",
            (
                f"Updated project through API: {project.name}. "
                f"Target: {old_target} -> {target}. "
                f"Achieved: {old_achieved} -> {achieved}."
            ),
            project.id
        )

        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Project updated successfully.",
            "project": api_project_json(project)
        }), 200

    except (ValueError, TypeError) as error:
        db.session.rollback()

        return jsonify({
            "success": False,
            "message": str(error)
        }), 400

    except Exception:
        db.session.rollback()
        app.logger.exception("API project update failed")

        return jsonify({
            "success": False,
            "message": "Unable to update project."
        }), 500


# ==================================================
# REST API - GET ALL ACTIVITIES
# ==================================================

@app.route("/api/activities", methods=["GET"])
@login_required
def api_get_activities():

    query = Activity.query

    if current_user.role != "admin":
        query = query.filter_by(user_id=current_user.id)

    activities_list = query.order_by(
        Activity.activity_date.desc()
    ).all()

    return jsonify({
        "success": True,
        "count": len(activities_list),
        "activities": [
            api_activity_json(activity)
            for activity in activities_list
        ]
    }), 200


# ==================================================
# REST API - CREATE ACTIVITY
# ==================================================

@app.route("/api/activities", methods=["POST"])
@login_required
def api_create_activity():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "success": False,
            "message": "Please send valid JSON data."
        }), 400

    try:
        project_id = int(data.get("project_id"))
        quantity = int(data.get("quantity"))

        activity_name = str(
            data.get("activity_name", "")
        ).strip()

        description = str(
            data.get("description", "")
        ).strip()

        activity_date = date.fromisoformat(
            data.get("activity_date", "")
        )

        if not activity_name:
            raise ValueError("Activity name is required.")

        if len(activity_name) > 150:
            raise ValueError("Activity name is too long.")

        if quantity < 1:
            raise ValueError(
                "Quantity must be greater than or equal to 1."
            )

        if len(description) > 10000:
            raise ValueError("Description is too long.")

        project = db.session.get(Project, project_id)

        if project is None:
            raise ValueError("Project not found.")

        activity = Activity(
            project_id=project.id,
            user_id=current_user.id,
            activity_name=activity_name,
            quantity=quantity,
            description=description,
            activity_date=activity_date
        )

        project.achieved += quantity
        update_project_status(project)

        db.session.add(activity)
        db.session.flush()

        record_audit(
            "Activity Created",
            (
                f"Created activity through API: {activity_name}, "
                f"quantity {quantity}, project {project.name}."
            ),
            project.id
        )

        db.session.commit()

        return jsonify({
            "success": True,
            "message": "Activity created successfully.",
            "activity": api_activity_json(activity)
        }), 201

    except (ValueError, TypeError) as error:
        db.session.rollback()

        return jsonify({
            "success": False,
            "message": str(error)
        }), 400

    except Exception:
        db.session.rollback()
        app.logger.exception("API activity creation failed")

        return jsonify({
            "success": False,
            "message": "Unable to create activity."
        }), 500


# ==================================================
# LOGOUT
# ==================================================

@app.route("/logout", methods=["POST"])
@login_required
def logout():

    logout_user()

    flash(
        "You have logged out successfully.",
        "success"
    )

    return redirect(url_for("login"))


# ==================================================
# HEALTH CHECK API
# ==================================================

@app.route("/health")
def health():

    return jsonify({
        "application": "GreenTrack",
        "status": "healthy"
    }), 200


# ==================================================
# ERROR HANDLERS
# ==================================================

@app.errorhandler(403)
def forbidden(error):
    return render_template(
        "base.html"
    ), 403


@app.errorhandler(404)
def page_not_found(error):
    return (
        "<h1>404 - Page Not Found</h1>"
        "<p>The requested page could not be found.</p>",
        404
    )


@app.errorhandler(500)
def internal_server_error(error):
    db.session.rollback()
    app.logger.exception("Internal server error")
    return (
        "<h1>500 - Internal Server Error</h1>"
        "<p>Something went wrong. Please try again.</p>",
        500
    )



# ==================================================
# DATABASE INITIALIZATION
# ==================================================

with app.app_context():
    db.create_all()
    print("GreenTrack database initialized successfully!")
    print("Database tables:", list(db.metadata.tables.keys()))


# ==================================================
# RUN LOCAL DEVELOPMENT SERVER
# ==================================================

if __name__ == "__main__":
    app.run(debug=True)
