from functools import wraps

from flask import session, jsonify


def login_user(user):
    session["user_id"] = user["id"]
    session["username"] = user["username"]
    session["role"] = user["role"]
    session["name"] = user["name"]


def logout_user():
    session.clear()


def get_current_user():
    if "user_id" not in session:
        return None

    return {
        "id": session.get("user_id"),
        "username": session.get("username"),
        "role": session.get("role"),
        "name": session.get("name")
    }


def login_required(function):

    @wraps(function)
    def decorated_function(*args, **kwargs):

        if "user_id" not in session:

            return jsonify({
                "success": False,
                "message": "Authentication required"
            }), 401

        return function(*args, **kwargs)

    return decorated_function


def role_required(*allowed_roles):

    def decorator(function):

        @wraps(function)
        def decorated_function(*args, **kwargs):

            if "user_id" not in session:

                return jsonify({
                    "success": False,
                    "message": "Authentication required"
                }), 401

            user_role = session.get("role")

            if user_role not in allowed_roles:

                return jsonify({
                    "success": False,
                    "message": "You do not have permission to perform this action"
                }), 403

            return function(*args, **kwargs)

        return decorated_function

    return decorator