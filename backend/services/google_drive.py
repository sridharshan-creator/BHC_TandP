import os
import re
from pathlib import Path

from dotenv import load_dotenv
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

from services.google_oauth import get_oauth_drive_service

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR.parent / ".env"
load_dotenv(ENV_FILE)

FOLDER_MIME = "application/vnd.google-apps.folder"
REPORTING_ROOT_NAME = "BHC-DTP-Reporting"


def _drive():
    drive = get_oauth_drive_service()
    if drive is None:
        raise RuntimeError(
            "Google Drive is not authorized. Open "
            "http://127.0.0.1:5000/authorize and complete Google authorization."
        )
    return drive


def _configured_id():
    value = os.getenv("GOOGLE_DRIVE_FOLDER_ID", "").strip()
    if not value:
        raise RuntimeError(
            "GOOGLE_DRIVE_FOLDER_ID is missing from backend/.env."
        )
    return value


def _escape_q(value):
    return str(value).replace("\\", "\\\\").replace("'", "\\'")


def _root_context():
    # Returns (root_id, is_shared_drive).
    drive = _drive()
    configured = _configured_id()

    try:
        item = drive.files().get(
            fileId=configured,
            fields="id,name,mimeType,driveId",
            supportsAllDrives=True,
        ).execute()

        if item.get("mimeType") == FOLDER_MIME:
            return item["id"], bool(item.get("driveId"))

    except HttpError:
        pass

    try:
        shared_drive = drive.drives().get(
            driveId=configured,
            fields="id,name",
        ).execute()
        return shared_drive["id"], True
    except HttpError as exc:
        raise RuntimeError(
            "GOOGLE_DRIVE_FOLDER_ID is not a usable Google Drive folder "
            f"or Shared Drive ID. Google returned: {exc}"
        ) from exc

def _find_child_folder(drive, parent_id, name):
    safe_name = _escape_q(name)
    result = drive.files().list(
        q=(
            f"'{parent_id}' in parents "
            f"and name='{safe_name}' "
            f"and mimeType='{FOLDER_MIME}' "
            f"and trashed=false"
        ),
        spaces="drive",
        fields="files(id,name,mimeType,webViewLink,driveId)",
        pageSize=20,
        includeItemsFromAllDrives=True,
        supportsAllDrives=True,
    ).execute()
    files = result.get("files", [])
    return files[0] if files else None


def _create_folder(drive, parent_id, name):
    return drive.files().create(
        body={
            "name": name,
            "mimeType": FOLDER_MIME,
            "parents": [parent_id],
        },
        fields="id,name,mimeType,webViewLink,driveId",
        supportsAllDrives=True,
    ).execute()


def get_or_create_folder(parent_id, name):
    drive = _drive()
    existing = _find_child_folder(drive, parent_id, name)
    return existing or _create_folder(drive, parent_id, name)


def get_report_folder(reporting_period):
    drive = _drive()
    root_id, is_shared_drive = _root_context()

    period = " ".join(str(reporting_period or "").strip().split())
    if not period:
        period = "Unspecified Period"

    year_match = re.search(r"\b(20\d{2})\b", period)
    year = year_match.group(1) if year_match else "Unsorted"

    parent_id = root_id

    # When GOOGLE_DRIVE_FOLDER_ID is the Shared Drive ID, keep the
    # application data inside BHC-DTP-Reporting. When it is already a
    # normal folder ID, use that folder directly.
    if is_shared_drive:
        app_root = _find_child_folder(drive, root_id, REPORTING_ROOT_NAME)
        if not app_root:
            app_root = _create_folder(drive, root_id, REPORTING_ROOT_NAME)
        parent_id = app_root["id"]

    year_folder = _find_child_folder(drive, parent_id, year)
    if not year_folder:
        year_folder = _create_folder(drive, parent_id, year)

    month = period
    if year_match:
        month = period.replace(year, "", 1).strip(" -/_")
    if not month:
        month = "Unspecified Period"

    month_folder = _find_child_folder(drive, year_folder["id"], month)
    if not month_folder:
        month_folder = _create_folder(drive, year_folder["id"], month)

    return month_folder

def upload_file(file_path, file_name, mime_type=None, reporting_period=None):
    drive = _drive()

    if not os.path.isfile(file_path):
        raise RuntimeError(f"Temporary upload file does not exist: {file_path}")

    if reporting_period:
        try:
            folder = get_report_folder(reporting_period)
        except Exception as folder_error:
            # Some Shared Drive roles allow file creation but not folder
            # creation. In that case, upload directly into the configured
            # storage folder instead of failing the report submission.
            print("Report folder creation warning:", folder_error)
            folder = {"id": _root_context()[0]}
    else:
        folder = {"id": _root_context()[0]}

    metadata = {
        "name": os.path.basename(file_name),
        "parents": [folder["id"]],
    }

    media = MediaFileUpload(
        file_path,
        mimetype=mime_type or "application/octet-stream",
        resumable=True,
    )

    try:
        return drive.files().create(
            body=metadata,
            media_body=media,
            fields="id,name,mimeType,webViewLink,webContentLink,parents,driveId",
            supportsAllDrives=True,
        ).execute()
    except HttpError as exc:
        raise RuntimeError(
            "Google Drive upload failed. Make sure the authorized Google "
            "account has Editor/Content Manager access to the Shared Drive "
            f"and that GOOGLE_DRIVE_FOLDER_ID is correct. Google returned: {exc}"
        ) from exc


def update_drive_file(file_id, file_name=None):
    drive = _drive()
    metadata = {"name": file_name} if file_name else {}
    return drive.files().update(
        fileId=file_id,
        body=metadata,
        fields="id,name,mimeType,webViewLink,parents,driveId",
        supportsAllDrives=True,
    ).execute()


def delete_drive_file(file_id):
    drive = _drive()
    drive.files().delete(
        fileId=file_id,
        supportsAllDrives=True,
    ).execute()
    return True
