
import os
from dotenv import load_dotenv

load_dotenv()

database_url = os.getenv(
    "DATABASE_URL",
    "sqlite:///greentrack.db"
)

# Convert Render's older PostgreSQL URL format if needed
if database_url.startswith("postgres://"):
    database_url = database_url.replace(
        "postgres://",
        "postgresql://",
        1
    )


class Config:
    SECRET_KEY = os.getenv(
        "SECRET_KEY",
        "greentrack-development-secret-key"
    )

    SQLALCHEMY_DATABASE_URI = database_url

    SQLALCHEMY_TRACK_MODIFICATIONS = False
