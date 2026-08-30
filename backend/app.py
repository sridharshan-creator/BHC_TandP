import os
import secrets
import tempfile
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path

from flask import Flask, jsonify, request, session, redirect
from flask_cors import CORS
from dotenv import load_dotenv

from services.drive_database import (
    read_database,
    update_database,
)

from services.google_drive import (
    upload_file,
    delete_drive_file,
)


# ============================================================
# PROJECT PATHS / ENVIRONMENT
# ============================================================

BASE_DIR = Path(__file__).resolve().parent
ENV_FILE = BASE_DIR / ".env"

load_dotenv(ENV_FILE, override=True)


# ============================================================
# FLASK APP
# ============================================================

app = Flask(__name__)

app.secret_key = os.getenv(
    "FLASK_SECRET_KEY",
    "dev-secret-key-change-later"
)


# ============================================================
# SESSION SETTINGS
# ============================================================

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

# For local HTTP testing this must remain False.
# For HTTPS production deployment on Render, this should be True.
app.config["SESSION_COOKIE_SECURE"] = (
    os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true"
)


# ============================================================
# CORS
# ============================================================

frontend_origin = os.getenv(
    "FRONTEND_ORIGIN",
    ""
).strip()

allowed_origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5177",
    "http://127.0.0.1:5177",
    "http://localhost:5175",
    "http://127.0.0.1:5175",
    "https://bhc-tandp-1.onrender.com",
]

if frontend_origin:
    allowed_origins.append(frontend_origin)

CORS(
    app,
    resources={
        r"/api/.*": {
            "origins": allowed_origins,
            "methods": [
                "GET",
                "POST",
                "PUT",
                "DELETE",
                "OPTIONS"
            ],
            "allow_headers": [
                "Content-Type",
                "Authorization"
            ]
        }
    },
    supports_credentials=True
)

# ============================================================
# CORS SAFETY NET
# ============================================================

@app.after_request
def add_cors_headers(response):

    origin = request.headers.get("Origin")

    if origin and origin in allowed_origins:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Credentials"] = "true"
        response.headers["Access-Control-Allow-Methods"] = (
            "GET, POST, PUT, DELETE, OPTIONS"
        )
        response.headers["Access-Control-Allow-Headers"] = (
            "Content-Type, Authorization"
        )
        response.headers["Vary"] = "Origin"

    return response


@app.before_request
def handle_preflight():

    if request.method == "OPTIONS":
        response = jsonify({"success": True})
        origin = request.headers.get("Origin")

        if origin and origin in allowed_origins:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Credentials"] = "true"
            response.headers["Access-Control-Allow-Methods"] = (
                "GET, POST, PUT, DELETE, OPTIONS"
            )
            response.headers["Access-Control-Allow-Headers"] = (
                "Content-Type, Authorization"
            )
            response.headers["Vary"] = "Origin"

        return response, 200

    return None


# ============================================================
# HELPERS
# ============================================================

def now_iso():
    return datetime.now(timezone.utc).isoformat()


def generate_id(prefix=""):
    return prefix + secrets.token_hex(8)


def add_audit_log(
    database,
    action,
    performed_by,
    target_type,
    target_id,
    details=""
):
    if "auditLog" not in database:
        database["auditLog"] = []

    database["auditLog"].append({
        "id": generate_id("audit_"),
        "action": action,
        "performedBy": performed_by,
        "targetType": target_type,
        "targetId": target_id,
        "details": details,
        "timestamp": now_iso()
    })


def get_current_user():
    return session.get("user")


def login_required(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        user = get_current_user()

        if not user:
            return jsonify({
                "success": False,
                "message": "Authentication required."
            }), 401

        return function(*args, **kwargs)

    return wrapper


def superadmin_required(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        user = get_current_user()

        if not user:
            return jsonify({
                "success": False,
                "message": "Authentication required."
            }), 401

        if user.get("role") != "superadmin":
            return jsonify({
                "success": False,
                "message": "Super Admin access required."
            }), 403

        return function(*args, **kwargs)

    return wrapper


def public_user(staff):

    return {
        "id": staff.get("id"),
        "name": staff.get("name"),
        "designation": staff.get("designation"),
        "role": staff.get("role"),
        "username": (
            staff.get("username")
            or staff.get("email")
            or staff.get("id")
        ),
        "status": staff.get("status")
    }


def find_staff_by_email(database, email):

    email = email.strip().lower()

    for staff in database.get("staff", []):

        username = (
            staff.get("username", "")
            .strip()
            .lower()
        )

        if username == email:
            return staff

    return None


def find_staff_by_id(database, staff_id):

    for staff in database.get("staff", []):

        if staff.get("id") == staff_id:
            return staff

    return None


def normalize_reporting_period(value):
    return " ".join(str(value or "").strip().split()).lower()


def find_existing_report(database, staff_id, username, reporting_period):
    target_period = normalize_reporting_period(reporting_period)

    for report in database.get("reports", []):
        same_owner = (
            report.get("submittedById") == staff_id
            or (username and report.get("submitted_by", "").strip().lower() == username.strip().lower())
        )

        if same_owner and normalize_reporting_period(report.get("reporting_period")) == target_period:
            return report

    return None


def find_report_by_id(database, report_id):

    for report in database.get("reports", []):

        if report.get("id") == report_id:
            return report

    return None


# ============================================================
# HOME
# ============================================================

@app.route("/")
def home():

    return jsonify({
        "success": True,
        "message": "BHC DTP Reporting Portal Backend is running"
    })


# ============================================================
# HEALTH CHECK
# ============================================================

@app.route("/api/health")
def health():

    return jsonify({
        "success": True,
        "status": "healthy"
    })


# ============================================================
# PASSWORD LOGIN

@app.route(
    "/api/login",
    methods=["POST"]
)
def login():

    try:

        data = request.get_json(silent=True) or {}

        identifier = str(
            data.get("username", data.get("email", ""))
        ).strip()

        password = str(data.get("password", ""))

        if not identifier:
            return jsonify({
                "success": False,
                "message": "Email, username, or staff ID is required."
            }), 400

        if not password:
            return jsonify({
                "success": False,
                "message": "Password is required."
            }), 400

        # Login must not depend on Google OAuth being authorized.
        # The Google Drive connection is used for storage; local database.json
        # is used only as a login bootstrap when Drive OAuth is not yet available.
        try:
            database = read_database()
        except Exception as drive_error:
            print("Login database fallback:", drive_error)
            local_database_path = BASE_DIR / "database.json"
            if not local_database_path.exists():
                raise
            import json
            with open(local_database_path, "r", encoding="utf-8") as f:
                database = json.load(f)

        identifier_lower = identifier.lower()
        staff = None

        for item in database.get("staff", []):

            username_value = str(
                item.get("username", "")
            ).strip().lower()

            email_value = str(
                item.get("email", "")
            ).strip().lower()

            id_value = str(
                item.get("id", "")
            ).strip().lower()

            if identifier_lower and identifier_lower in {
                username_value,
                email_value,
                id_value
            }:
                staff = item
                break

        if not staff:
            return jsonify({
                "success": False,
                "message": "Invalid username or password."
            }), 401

        if staff.get("status") != "Active":
            return jsonify({
                "success": False,
                "message": "This staff account is inactive."
            }), 403

        stored_password = str(staff.get("password", ""))

        if not stored_password or not secrets.compare_digest(
            password,
            stored_password
        ):
            return jsonify({
                "success": False,
                "message": "Invalid username or password."
            }), 401

        user = public_user(staff)

        session.clear()
        session["user"] = user
        session.modified = True

        # Do not write the audit log to Google Drive during login.
        # Otherwise a missing/expired Drive OAuth token can incorrectly turn
        # a valid staff login into HTTP 500. The authenticated session is created
        # first; Drive writes are performed by protected application operations.

        return jsonify({
            "success": True,
            "message": "Login successful.",
            "user": user
        })

    except Exception as e:

        return jsonify({
            "success": False,
            "message": "Login failed.",
            "error": str(e)
        }), 500


# ============================================================
# LOGOUT
# ============================================================

# ============================================================

@app.route(
    "/api/logout",
    methods=["POST"]
)
def logout():

    session.clear()

    return jsonify({
        "success": True,
        "message": "Logged out successfully."
    })


# ============================================================
# CURRENT USER
# ============================================================

@app.route("/api/me")
@login_required
def me():

    return jsonify({
        "success": True,
        "user": get_current_user()
    })


# ============================================================
# STAFF DASHBOARD
# ============================================================

@app.route("/api/staff/dashboard")
@login_required
def staff_dashboard():

    try:

        user = get_current_user()

        database = read_database()

        reports = database.get(
            "reports",
            []
        )

        my_reports = [
            report
            for report in reports
            if (
                report.get("submittedById")
                == user.get("id")
                or
                report.get("submitted_by")
                == user.get("username")
            )
        ]

        return jsonify({
            "success": True,
            "statistics": {
                "myReports": len(my_reports),

                "pendingReports": len([
                    report
                    for report in my_reports
                    if report.get("status")
                    in [
                        "Pending",
                        "Submitted",
                        "Under Review"
                    ]
                ]),

                "approvedReports": len([
                    report
                    for report in my_reports
                    if report.get("status")
                    == "Approved"
                ]),

                "rejectedReports": len([
                    report
                    for report in my_reports
                    if report.get("status")
                    == "Rejected"
                ])
            }
        })

    except Exception as e:

        return jsonify({
            "success": False,
            "message": "Unable to load staff dashboard.",
            "error": str(e)
        }), 500


# ============================================================
# SUBMIT REPORT
# ============================================================

@app.route(
    "/api/reports",
    methods=["POST"]
)
@login_required
def submit_report():

    temp_path = None

    try:

        user = get_current_user()

        # ----------------------------------------------------
        # FILE
        # ----------------------------------------------------

        if "file" not in request.files:

            return jsonify({
                "success": False,
                "message": "No report file provided."
            }), 400

        file = request.files["file"]

        if not file or not file.filename:

            return jsonify({
                "success": False,
                "message": "No report file selected."
            }), 400

        # ----------------------------------------------------
        # FORM DATA
        # ----------------------------------------------------

        report_name = request.form.get(
            "report_name",
            file.filename
        ).strip()

        reporting_period = request.form.get(
            "reporting_period",
            ""
        ).strip()

        department = request.form.get(
            "department",
            ""
        ).strip()

        notes = request.form.get(
            "notes",
            ""
        ).strip()

        if not reporting_period:
            return jsonify({
                "success": False,
                "message": "Reporting period is required."
            }), 400

        if not department:
            return jsonify({
                "success": False,
                "message": "Department is required."
            }), 400

        # Read the database before uploading so duplicate submissions
        # are blocked without creating an orphaned Drive file.
        database = read_database()

        duplicate = find_existing_report(
            database,
            user.get("id"),
            user.get("username", ""),
            reporting_period
        )

        if duplicate:
            return jsonify({
                "success": False,
                "message": (
                    f"You have already submitted a report for "
                    f"{duplicate.get('reporting_period')}."
                ),
                "existingReport": duplicate
            }), 409

        if not report_name:

            return jsonify({
                "success": False,
                "message": "Report name is required."
            }), 400

        # ----------------------------------------------------
        # TEMPORARY FILE
        # ----------------------------------------------------

        safe_filename = os.path.basename(file.filename)

        if not safe_filename:
            return jsonify({
                "success": False,
                "message": "Invalid report filename."
            }), 400

        # Store the upload in a unique temporary file so two staff
        # members can safely upload files with the same filename.
        temp_fd, temp_path = tempfile.mkstemp(
            prefix="bhc_dtp_",
            suffix=Path(safe_filename).suffix
        )
        os.close(temp_fd)

        file.save(temp_path)

        # ----------------------------------------------------
        # GOOGLE DRIVE UPLOAD
        # ----------------------------------------------------

        # Use a predictable Drive filename and year/month folders.
        safe_period = "-".join(
            part for part in reporting_period.replace("/", "-").split()
            if part
        )
        drive_filename = f"{user.get('id')}_{safe_period}_{safe_filename}"

        uploaded_file = upload_file(
            temp_path,
            drive_filename,
            file.content_type,
            reporting_period=reporting_period
        )

        # ----------------------------------------------------
        # DATABASE
        # ----------------------------------------------------

        reports = database.setdefault(
            "reports",
            []
        )

        report_seq = database.setdefault(
            "reportSeq",
            {}
        )

        year = str(
            datetime.now().year
        )

        current_seq = int(
            report_seq.get(
                year,
                0
            )
        ) + 1

        report_seq[year] = current_seq

        report_id = (
            f"RPT-{year}-{current_seq:04d}"
        )

        # ----------------------------------------------------
        # REPORT RECORD
        # ----------------------------------------------------

        report = {
            "id": report_id,

            "report_name": report_name,

            "reporting_period": reporting_period,

            "department": department,

            "submitted_by": user.get(
                "username"
            ),

            "submittedById": user.get(
                "id"
            ),

            "submittedByName": user.get(
                "name"
            ),

            "status": "Submitted",

            "notes": notes,

            "reviewedBy": None,

            "reviewedAt": None,

            "reviewComment": "",

            "file": uploaded_file,

            "fileId": uploaded_file.get(
                "id"
            ),

            "fileName": uploaded_file.get(
                "name"
            ),

            "webViewLink": uploaded_file.get(
                "webViewLink"
            ),

            "createdAt": now_iso(),

            "updatedAt": now_iso()
        }

        reports.append(report)

        # ----------------------------------------------------
        # AUDIT
        # ----------------------------------------------------

        add_audit_log(
            database,
            "SUBMIT_REPORT",
            user.get("id"),
            "report",
            report_id,
            (
                f"Report submitted by "
                f"{user.get('username')}."
            )
        )

        update_database(database)

        return jsonify({
            "success": True,
            "message": (
                "Report submitted successfully."
            ),
            "report": report
        }), 201

    except Exception as e:

        # If Drive upload succeeded but database persistence failed,
        # remove the newly uploaded file to avoid an orphan.
        try:
            if "uploaded_file" in locals() and uploaded_file.get("id"):
                delete_drive_file(uploaded_file.get("id"))
        except Exception as cleanup_error:
            print("Drive cleanup warning:", cleanup_error)

        return jsonify({
            "success": False,
            "message": "Report submission failed.",
            "error": str(e)
        }), 500

    finally:

        if (
            temp_path
            and os.path.exists(temp_path)
        ):

            try:
                os.remove(temp_path)
            except Exception:
                pass


# ============================================================
# STAFF - MY REPORTS
# ============================================================

@app.route("/api/reports/my")
@login_required
def my_reports():

    try:

        user = get_current_user()

        database = read_database()

        reports = database.get(
            "reports",
            []
        )

        my_reports = [
            report
            for report in reports
            if (
                report.get("submittedById")
                == user.get("id")
                or
                report.get("submitted_by")
                == user.get("username")
            )
        ]

        my_reports.reverse()

        return jsonify({
            "success": True,
            "reports": my_reports
        })

    except Exception as e:

        return jsonify({
            "success": False,
            "message": (
                "Unable to load your reports."
            ),
            "error": str(e)
        }), 500


# ============================================================
# STAFF - VIEW ONE REPORT
# ============================================================

@app.route(
    "/api/reports/<report_id>"
)
@login_required
def view_report(report_id):

    try:

        user = get_current_user()

        database = read_database()

        report = find_report_by_id(
            database,
            report_id
        )

        if not report:

            return jsonify({
                "success": False,
                "message": "Report not found."
            }), 404

        # ----------------------------------------------------
        # SUPER ADMIN CAN VIEW EVERYTHING
        # STAFF CAN ONLY VIEW THEIR OWN
        # ----------------------------------------------------

        if user.get("role") != "superadmin":

            owner_id = report.get(
                "submittedById"
            )

            owner_email = report.get(
                "submitted_by"
            )

            if (
                owner_id != user.get("id")
                and
                owner_email != user.get("username")
            ):

                return jsonify({
                    "success": False,
                    "message": (
                        "You do not have permission "
                        "to view this report."
                    )
                }), 403

        return jsonify({
            "success": True,
            "report": report
        })

    except Exception as e:

        return jsonify({
            "success": False,
            "message": "Unable to load report.",
            "error": str(e)
        }), 500


# ============================================================
# SUPER ADMIN DASHBOARD
# ============================================================

@app.route(
    "/api/admin/dashboard"
)
@superadmin_required
def admin_dashboard():

    try:

        database = read_database()

        staff = database.get(
            "staff",
            []
        )

        reports = database.get(
            "reports",
            []
        )

        students = database.get(
            "students",
            []
        )

        companies = database.get(
            "companies",
            []
        )

        followups = database.get(
            "followups",
            []
        )

        active_staff = [
            item
            for item in staff
            if item.get("status")
            == "Active"
        ]

        pending_reports = [
            item
            for item in reports
            if item.get("status")
            in [
                "Pending",
                "Submitted",
                "Under Review"
            ]
        ]

        return jsonify({
            "success": True,

            "statistics": {

                "totalStaff": len(staff),

                "activeStaff": len(
                    active_staff
                ),

                "totalReports": len(
                    reports
                ),

                "pendingReports": len(
                    pending_reports
                ),

                "totalStudents": len(
                    students
                ),

                "totalCompanies": len(
                    companies
                ),

                "pendingFollowups": len([
                    item
                    for item in followups
                    if item.get("status")
                    == "Follow-up Required"
                ])
            }
        })

    except Exception as e:

        return jsonify({
            "success": False,
            "message": (
                "Unable to load admin dashboard."
            ),
            "error": str(e)
        }), 500


# ============================================================
# SUPER ADMIN - STAFF LIST
# ============================================================

@app.route(
    "/api/admin/staff"
)
@superadmin_required
def get_staff():

    try:

        database = read_database()

        staff = database.get(
            "staff",
            []
        )

        return jsonify({
            "success": True,

            "staff": [
                public_user(item)
                for item in staff
            ]
        })

    except Exception as e:

        return jsonify({
            "success": False,
            "message": "Unable to load staff.",
            "error": str(e)
        }), 500


# ============================================================
# SUPER ADMIN - CREATE STAFF
# ============================================================

@app.route(
    "/api/admin/staff",
    methods=["POST"]
)
@superadmin_required
def create_staff():

    try:

        data = request.get_json(
            silent=True
        ) or {}

        name = (
            data.get(
                "name",
                ""
            )
            .strip()
        )

        designation = (
            data.get(
                "designation",
                ""
            )
            .strip()
        )

        email = (
            data.get(
                "email",
                ""
            )
            .strip()
            .lower()
        )

        password = (
            data.get(
                "password",
                ""
            )
            .strip()
        )

        role = (
            data.get(
                "role",
                "staff"
            )
            .strip()
            .lower()
        )

        if not name or not email:

            return jsonify({
                "success": False,
                "message": (
                    "Name and email are required."
                )
            }), 400

        if role not in [
            "staff",
            "admin",
            "superadmin"
        ]:

            return jsonify({
                "success": False,
                "message": "Invalid staff role."
            }), 400

        database = read_database()

        staff_members = database.setdefault(
            "staff",
            []
        )

        for staff in staff_members:

            existing_email = (
                staff.get(
                    "username",
                    ""
                )
                .strip()
                .lower()
            )

            if existing_email == email:

                return jsonify({
                    "success": False,
                    "message": (
                        "This email is already "
                        "registered."
                    )
                }), 409

        staff_id = generate_id(
            "staff_"
        )

        new_staff = {
            "id": staff_id,

            "name": name,

            "designation": designation,

            "role": role,

            "username": email,

            "password": password,

            "status": "Active"
        }

        staff_members.append(
            new_staff
        )

        current_user = get_current_user()

        add_audit_log(
            database,
            "CREATE_STAFF",
            current_user.get("id"),
            "staff",
            staff_id,
            (
                f"Created staff account "
                f"for {email}."
            )
        )

        update_database(database)

        return jsonify({
            "success": True,
            "message": (
                "Staff account created successfully."
            ),
            "staff": public_user(
                new_staff
            )
        }), 201

    except Exception as e:

        return jsonify({
            "success": False,
            "message": "Unable to create staff.",
            "error": str(e)
        }), 500


# ============================================================
# SUPER ADMIN - UPDATE STAFF
# ============================================================

@app.route(
    "/api/admin/staff/<staff_id>",
    methods=["PUT"]
)
@superadmin_required
def update_staff(staff_id):

    try:

        data = request.get_json(
            silent=True
        ) or {}

        database = read_database()

        staff_members = database.get(
            "staff",
            []
        )

        target = find_staff_by_id(
            database,
            staff_id
        )

        if not target:

            return jsonify({
                "success": False,
                "message": (
                    "Staff member not found."
                )
            }), 404

        # ----------------------------------------------------
        # NAME
        # ----------------------------------------------------

        if "name" in data:

            target["name"] = (
                str(data["name"])
                .strip()
            )

        # ----------------------------------------------------
        # DESIGNATION
        # ----------------------------------------------------

        if "designation" in data:

            target["designation"] = (
                str(data["designation"])
                .strip()
            )

        # ----------------------------------------------------
        # EMAIL
        # ----------------------------------------------------

        if "email" in data:

            new_email = (
                str(data["email"])
                .strip()
                .lower()
            )

            if not new_email:

                return jsonify({
                    "success": False,
                    "message": (
                        "Email cannot be empty."
                    )
                }), 400

            for staff in staff_members:

                if staff.get("id") == staff_id:
                    continue

                existing_email = (
                    staff.get(
                        "username",
                        ""
                    )
                    .strip()
                    .lower()
                )

                if existing_email == new_email:

                    return jsonify({
                        "success": False,
                        "message": (
                            "This email is already "
                            "used by another "
                            "staff member."
                        )
                    }), 409

            target["username"] = new_email

        # ----------------------------------------------------
        # PASSWORD
        # ----------------------------------------------------

        if (
            "password" in data
            and data["password"]
        ):

            target["password"] = str(
                data["password"]
            )

        # ----------------------------------------------------
        # ROLE
        # ----------------------------------------------------

        if "role" in data:

            role = (
                str(data["role"])
                .strip()
                .lower()
            )

            if role not in [
                "staff",
                "admin",
                "superadmin"
            ]:

                return jsonify({
                    "success": False,
                    "message": "Invalid role."
                }), 400

            target["role"] = role

        # ----------------------------------------------------
        # STATUS
        # ----------------------------------------------------

        if "status" in data:

            status = (
                str(data["status"])
                .strip()
            )

            if status not in [
                "Active",
                "Inactive"
            ]:

                return jsonify({
                    "success": False,
                    "message": (
                        "Invalid account status."
                    )
                }), 400

            target["status"] = status

        current_user = get_current_user()

        add_audit_log(
            database,
            "UPDATE_STAFF",
            current_user.get("id"),
            "staff",
            staff_id,
            (
                "Staff account updated "
                "by Super Admin."
            )
        )

        update_database(database)

        # If the Super Admin changed their own email,
        # refresh the session user immediately.

        if (
            current_user.get("id")
            == staff_id
        ):

            session["user"] = public_user(
                target
            )

            session.modified = True

        return jsonify({
            "success": True,
            "message": (
                "Staff account updated successfully."
            ),
            "staff": public_user(
                target
            )
        })

    except Exception as e:

        return jsonify({
            "success": False,
            "message": "Unable to update staff.",
            "error": str(e)
        }), 500


# ============================================================
# SUPER ADMIN - REPORT LIST
# ============================================================

@app.route(
    "/api/admin/reports"
)
@superadmin_required
def admin_reports():

    try:

        database = read_database()

        reports = database.get(
            "reports",
            []
        )

        reports = list(
            reversed(reports)
        )

        return jsonify({
            "success": True,
            "reports": reports
        })

    except Exception as e:

        return jsonify({
            "success": False,
            "message": (
                "Unable to load reports."
            ),
            "error": str(e)
        }), 500


# ============================================================
# SUPER ADMIN - UPDATE REPORT
# ============================================================

@app.route(
    "/api/admin/reports/<report_id>",
    methods=["PUT"]
)
@superadmin_required
def update_report(report_id):

    try:

        data = request.get_json(
            silent=True
        ) or {}

        database = read_database()

        report = find_report_by_id(
            database,
            report_id
        )

        if not report:

            return jsonify({
                "success": False,
                "message": "Report not found."
            }), 404

        editable_fields = [
            "report_name",
            "reporting_period",
            "department",
            "notes"
        ]

        for field in editable_fields:
            if field in data:
                report[field] = str(data[field]).strip()

        if "status" in data:
            new_status = str(data["status"]).strip()
            allowed_statuses = [
                "Submitted",
                "Under Review",
                "Approved",
                "Rejected",
                "Needs Modification"
            ]

            if new_status not in allowed_statuses:
                return jsonify({
                    "success": False,
                    "message": "Invalid report status."
                }), 400

            report["status"] = new_status

            if new_status in ["Approved", "Rejected", "Needs Modification"]:
                current_user = get_current_user()
                report["reviewedBy"] = current_user.get("id")
                report["reviewedAt"] = now_iso()
                report["reviewComment"] = str(data.get("reviewComment", report.get("reviewComment", ""))).strip()

        if "reviewComment" in data:
            report["reviewComment"] = str(data["reviewComment"]).strip()

        report["updatedAt"] = now_iso()

        current_user = get_current_user()

        add_audit_log(
            database,
            "UPDATE_REPORT",
            current_user.get("id"),
            "report",
            report_id,
            (
                "Report modified by "
                "Super Admin."
            )
        )

        update_database(database)

        return jsonify({
            "success": True,
            "message": (
                "Report updated successfully."
            ),
            "report": report
        })

    except Exception as e:

        return jsonify({
            "success": False,
            "message": (
                "Unable to update report."
            ),
            "error": str(e)
        }), 500


# ============================================================
# SUPER ADMIN - DELETE REPORT
# ============================================================

@app.route(
    "/api/admin/reports/<report_id>",
    methods=["DELETE"]
)
@superadmin_required
def delete_report(report_id):

    try:

        database = read_database()

        reports = database.get(
            "reports",
            []
        )

        report = find_report_by_id(
            database,
            report_id
        )

        if not report:

            return jsonify({
                "success": False,
                "message": "Report not found."
            }), 404

        file_id = report.get(
            "fileId"
        )

        # ----------------------------------------------------
        # DELETE DRIVE FILE
        # ----------------------------------------------------

        if file_id:

            try:

                from services.google_drive import (
                    delete_drive_file
                )

                delete_drive_file(
                    file_id
                )

            except Exception as drive_error:

                print(
                    "Drive delete warning:",
                    drive_error
                )

        # ----------------------------------------------------
        # DELETE DATABASE RECORD
        # ----------------------------------------------------

        database["reports"] = [
            item
            for item in reports
            if item.get("id")
            != report_id
        ]

        current_user = get_current_user()

        add_audit_log(
            database,
            "DELETE_REPORT",
            current_user.get("id"),
            "report",
            report_id,
            (
                "Report deleted by "
                "Super Admin."
            )
        )

        update_database(database)

        return jsonify({
            "success": True,
            "message": (
                "Report deleted successfully."
            )
        })

    except Exception as e:

        return jsonify({
            "success": False,
            "message": (
                "Unable to delete report."
            ),
            "error": str(e)
        }), 500


# ============================================================
# SUPER ADMIN - AUDIT LOG
# ============================================================

@app.route(
    "/api/admin/audit-log"
)
@superadmin_required
def audit_log():

    try:

        database = read_database()

        logs = database.get(
            "auditLog",
            []
        )

        logs = list(
            reversed(logs)
        )

        return jsonify({
            "success": True,
            "auditLog": logs
        })

    except Exception as e:

        return jsonify({
            "success": False,
            "message": (
                "Unable to load audit log."
            ),
            "error": str(e)
        }), 500


# ============================================================
# GOOGLE OAUTH AUTHORIZATION
# ============================================================

@app.route("/authorize")
def authorize():

    try:
        from services.google_oauth import get_oauth_flow

        flow = get_oauth_flow()

        authorization_url, state = flow.authorization_url(
            access_type="offline",
            include_granted_scopes="true",
            prompt="consent"
        )

        session["oauth_state"] = state
        session["oauth_code_verifier"] = flow.code_verifier
        session.modified = True

        return redirect(authorization_url)

    except Exception as e:
        return jsonify({
            "success": False,
            "message": "Google authorization could not be started.",
            "error": str(e)
        }), 500


# ============================================================
# GOOGLE OAUTH CALLBACK
# ============================================================

@app.route("/oauth2callback")
def oauth2callback():

    try:
        from services.google_oauth import (
            get_oauth_flow,
            save_credentials
        )

        expected_state = session.get("oauth_state")
        code_verifier = session.get("oauth_code_verifier")

        if not expected_state or not code_verifier:
            return jsonify({
                "success": False,
                "message": "OAuth session expired. Please open /authorize again."
            }), 400

        returned_state = request.args.get("state")

        if returned_state != expected_state:
            return jsonify({
                "success": False,
                "message": "Invalid OAuth state."
            }), 400

        if request.args.get("error"):
            return jsonify({
                "success": False,
                "message": "Google authorization was cancelled.",
                "error": request.args.get("error")
            }), 400

        flow = get_oauth_flow()
        flow.code_verifier = code_verifier
        flow.fetch_token(authorization_response=request.url)

        save_credentials(flow.credentials)

        session.pop("oauth_state", None)
        session.pop("oauth_code_verifier", None)
        session.modified = True

        return """
        <!doctype html>
        <html>
        <head>
            <meta charset=\"utf-8\">
            <title>Google Drive Authorization Successful</title>
        </head>
        <body style=\"font-family:Arial,sans-serif;padding:40px;text-align:center\">
            <h2>Google Drive authorization successful.</h2>
            <p>You can close this window and return to the BHC DTP Portal.</p>
        </body>
        </html>
        """

    except Exception as e:
        return jsonify({
            "success": False,
            "message": "Google authorization failed.",
            "error": str(e)
        }), 500


# ============================================================
# GOOGLE DRIVE TEST
# ============================================================

@app.route(
    "/api/google-drive-test"
)
@login_required
def google_drive_test():

    try:

        from services.google_oauth import (
            get_oauth_drive_service
        )

        drive_service = (
            get_oauth_drive_service()
        )

        if drive_service is None:

            return jsonify({
                "success": False,
                "message": (
                    "Google account is "
                    "not authorized yet."
                ),
                "authorize_url": "/authorize"
            }), 401

        folder_id = os.getenv(
            "GOOGLE_DRIVE_FOLDER_ID"
        )

        if not folder_id:

            return jsonify({
                "success": False,
                "message": (
                    "GOOGLE_DRIVE_FOLDER_ID "
                    "is not configured."
                )
            }), 500

        result = (
            drive_service
            .files()
            .get(
                fileId=folder_id,
                fields="id,name,mimeType",
                supportsAllDrives=True
            )
            .execute()
        )

        return jsonify({
            "success": True,
            "message": (
                "Google Drive connection "
                "successful."
            ),
            "folder": result
        })

    except Exception as e:

        return jsonify({
            "success": False,
            "message": (
                "Google Drive connection failed."
            ),
            "error": str(e)
        }), 500


# ============================================================
# START FLASK
# ============================================================

if __name__ == "__main__":

    print("")
    print("=" * 60)
    print("BHC DTP REPORTING PORTAL")
    print("=" * 60)
    print("Environment file:", ENV_FILE)
    print("=" * 60)
    print("")

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True
    )