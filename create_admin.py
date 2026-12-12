
from getpass import getpass
from app import app, db
from models import User
from werkzeug.security import generate_password_hash


def create_admin():
    with app.app_context():
        name = input("Enter admin name: ").strip()
        email = input("Enter admin email: ").strip().lower()

        if not name or not email:
            print("Name and email are required.")
            return

        existing_user = User.query.filter_by(email=email).first()

        if existing_user:
            print("An account with this email already exists.")
            return

        password = getpass("Create admin password: ")
        confirm_password = getpass("Confirm admin password: ")

        if len(password) < 8:
            print("Password must contain at least 8 characters.")
            return

        if password != confirm_password:
            print("Passwords do not match.")
            return

        admin_user = User(
            name=name,
            email=email,
            password_hash=generate_password_hash(password),
            role="admin"
        )

        db.session.add(admin_user)
        db.session.commit()

        print("Admin account created successfully!")


if __name__ == "__main__":
    create_admin()
