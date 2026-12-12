# GreenTrack – Environmental Project Management System

## Project Overview
GreenTrack is a web-based Environmental Project Management System developed using Python Flask. It helps administrators and staff manage environmental projects, track activities, monitor progress, and maintain records through an interactive dashboard.

## Features
- User authentication and role-based access control.
- Admin and Staff user roles.
- Create, view, update, and delete environmental projects.
- Track environmental activities and achievements.
- Interactive dashboard with project statistics and charts.
- Automatic calculation of project progress and remaining targets.
- User management for administrators.
- Audit logs to track important system activities.
- REST API endpoints for projects and activities.
- CSRF protection and input validation.
- Responsive interface using Bootstrap.

## Technology Stack
- **Backend:** Python, Flask
- **Frontend:** HTML, CSS, JavaScript, Bootstrap
- **Database:** SQLite
- **ORM:** Flask-SQLAlchemy
- **Authentication:** Flask-Login
- **Security:** Flask-WTF CSRF Protection
- **Charts:** Chart.js
- **Version Control:** Git and GitHub

## Project Structure
```text
GreenTrack/
├── app.py
├── config.py
├── extensions.py
├── models.py
├── requirements.txt
├── .env
├── .gitignore
├── instance/
├── static/
│   ├── css/
│   ├── js/
│   └── images/
├── templates/
└── README.md
```

## Installation and Setup

### 1. Clone the repository
```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd GreenTrack
```

### 2. Create a virtual environment
```bash
python -m venv venv
```

### 3. Activate the virtual environment

Windows:
```bash
venv\Scripts\activate
```

### 4. Install dependencies
```bash
pip install -r requirements.txt
```

### 5. Configure environment variables
Create a `.env` file and configure your Flask secret key and database settings as required by the application.

### 6. Run the application
```bash
python app.py
```

Open your browser:
```text
http://127.0.0.1:5000
```

## REST API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | /health | Application health check |
| GET | /api/csrf-token | Generate CSRF token |
| GET | /api/projects | Retrieve all projects |
| GET | /api/projects/{id} | Retrieve a project |
| POST | /api/projects | Create a project (Admin) |
| PUT | /api/projects/{id} | Update a project (Admin) |
| GET | /api/activities | Retrieve activities |
| POST | /api/activities | Create an activity |

## Security
- Password hashing.
- Login authentication.
- Role-based authorization.
- CSRF protection.
- Input validation.
- Audit logging.

## Testing
The following functionalities were tested:
- User login and logout.
- Project CRUD operations.
- Activity CRUD operations.
- User management.
- Role-based access restrictions.
- Input validation.
- CSRF protection.
- REST API GET, POST, and PUT operations.
- Database persistence.

## Future Improvements
- Deploy the application to a cloud platform.
- Add automated email notifications.
- Introduce advanced reporting and analytics.
- Add downloadable project reports.
- Improve automated test coverage.

## Author
Developed as an Environmental Project Management System using Flask, Python, and SQLite.