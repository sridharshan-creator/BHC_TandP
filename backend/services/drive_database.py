import io
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaIoBaseDownload, MediaIoBaseUpload

from services.google_oauth import get_oauth_drive_service

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR / ".env"

load_dotenv(ENV_FILE, override=True)

DATABASE_FILENAME = "database.json"
LOCAL_DATABASE = BASE_DIR / DATABASE_FILENAME


def get_drive():
    return get_oauth_drive_service()


def get_folder_id():
    folder_id = os.getenv("GOOGLE_DRIVE_FOLDER_ID", "").strip()
    if not folder_id:
        raise RuntimeError("GOOGLE_DRIVE_FOLDER_ID is not configured.")
    return folder_id


def load_local_database():
    if not LOCAL_DATABASE.exists():
        raise FileNotFoundError(
            f"Local database.json not found: {LOCAL_DATABASE}"
        )
    with LOCAL_DATABASE.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_local_database(database):
    LOCAL_DATABASE.parent.mkdir(parents=True, exist_ok=True)
    tmp = LOCAL_DATABASE.with_suffix(".json.tmp")
    tmp.write_text(
        json.dumps(database, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    tmp.replace(LOCAL_DATABASE)


def _escape_q(value):
    return str(value).replace("\\", "\\\\").replace("'", "\\'")


def get_database_file(drive=None):
    drive = drive or get_drive()
    if drive is None:
        return None

    folder_id = get_folder_id()

    result = drive.files().list(
        q=(
            f"'{_escape_q(folder_id)}' in parents "
            f"and name='{DATABASE_FILENAME}' "
            f"and trashed=false"
        ),
        spaces="drive",
        fields="files(id,name,mimeType,webViewLink,driveId,modifiedTime)",
        pageSize=20,
        includeItemsFromAllDrives=True,
        supportsAllDrives=True,
    ).execute()

    files = result.get("files", [])
    return files[0] if files else None


def create_database_file(database=None, drive=None):
    drive = drive or get_drive()
    if drive is None:
        raise RuntimeError(
            "Google Drive is not authorized. Open "
            "http://127.0.0.1:5000/authorize first."
        )

    database = load_local_database() if database is None else database
    database_bytes = json.dumps(
        database, ensure_ascii=False, indent=2
    ).encode("utf-8")

    media = MediaIoBaseUpload(
        io.BytesIO(database_bytes),
        mimetype="application/json",
        resumable=False,
    )

    metadata = {
        "name": DATABASE_FILENAME,
        "parents": [get_folder_id()],
    }

    return drive.files().create(
        body=metadata,
        media_body=media,
        fields="id,name,mimeType,webViewLink,driveId,parents",
        supportsAllDrives=True,
    ).execute()


def _download_database(drive, database_file):
    request = drive.files().get_media(
        fileId=database_file["id"],
        supportsAllDrives=True,
    )
    downloaded = io.BytesIO()
    downloader = MediaIoBaseDownload(downloaded, request)

    done = False
    while not done:
        _, done = downloader.next_chunk()

    downloaded.seek(0)
    return json.loads(downloaded.read().decode("utf-8"))


def read_database():
    # Local database is always available as the emergency/bootstrap copy.
    local_database = load_local_database()

    drive = get_drive()
    if drive is None:
        return local_database

    try:
        database_file = get_database_file(drive)

        if not database_file:
            create_database_file(local_database, drive)
            return local_database

        remote_database = _download_database(drive, database_file)

        if not isinstance(remote_database, dict):
            raise ValueError("Google Drive database.json is not a JSON object.")

        save_local_database(remote_database)
        return remote_database

    except Exception as exc:
        # Never make login/dashboard unusable because Drive temporarily failed.
        print("Drive database read warning:", exc)
        return local_database


def update_database(database):
    # Always keep a valid local copy first.
    save_local_database(database)

    drive = get_drive()
    if drive is None:
        return {"local": True, "drive": False}

    try:
        database_file = get_database_file(drive)

        database_bytes = json.dumps(
            database, ensure_ascii=False, indent=2
        ).encode("utf-8")

        media = MediaIoBaseUpload(
            io.BytesIO(database_bytes),
            mimetype="application/json",
            resumable=False,
        )

        if not database_file:
            return create_database_file(database, drive)

        return drive.files().update(
            fileId=database_file["id"],
            media_body=media,
            fields="id,name,mimeType,webViewLink,driveId,parents",
            supportsAllDrives=True,
        ).execute()

    except Exception as exc:
        # The local copy is still valid. Do not turn an otherwise successful
        # application operation into HTTP 500 solely because database sync
        # temporarily failed.
        print("Drive database update warning:", exc)
        return {
            "local": True,
            "drive": False,
            "warning": str(exc),
        }
