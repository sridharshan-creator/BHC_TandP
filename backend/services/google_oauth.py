import os

# Allow OAuth over HTTP during LOCAL DEVELOPMENT only.
# Do NOT use this setting in production.
if os.getenv("FLASK_ENV", "development").lower() == "development":
    os.environ["OAUTHLIB_INSECURE_TRANSPORT"] = "1"
from pathlib import Path

from dotenv import load_dotenv
from google_auth_oauthlib.flow import Flow
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BASE_DIR.parent
ENV_FILE = PROJECT_DIR / ".env"
load_dotenv(ENV_FILE)

OAUTH_CLIENT_FILE = BASE_DIR / "credentials" / "oauth_client.json"
TOKEN_FILE = BASE_DIR / "credentials" / "token.json"

SCOPES = ["https://www.googleapis.com/auth/drive"]

REDIRECT_URI = os.getenv(
    "GOOGLE_REDIRECT_URI",
    "http://127.0.0.1:5000/oauth2callback",
).strip()


def get_oauth_flow():
    if not OAUTH_CLIENT_FILE.exists():
        raise FileNotFoundError(
            f"Google OAuth client file not found: {OAUTH_CLIENT_FILE}"
        )

    flow = Flow.from_client_secrets_file(
        str(OAUTH_CLIENT_FILE),
        scopes=SCOPES,
        redirect_uri=REDIRECT_URI,
    )
    return flow


def save_credentials(credentials):
    TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
    TOKEN_FILE.write_text(credentials.to_json(), encoding="utf-8")


def load_credentials():
    if not TOKEN_FILE.exists():
        return None

    try:
        credentials = Credentials.from_authorized_user_file(
            str(TOKEN_FILE), SCOPES
        )
    except Exception as exc:
        print("Google token load warning:", exc)
        return None

    try:
        if credentials.expired and credentials.refresh_token:
            credentials.refresh(Request())
            save_credentials(credentials)
    except Exception as exc:
        print("Google token refresh warning:", exc)
        return None

    if not credentials.valid:
        return None

    return credentials


def get_oauth_drive_service():
    credentials = load_credentials()
    if credentials is None:
        return None

    return build(
        "drive",
        "v3",
        credentials=credentials,
        cache_discovery=False,
    )
