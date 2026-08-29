BHC DTP PORTAL - PRODUCTION-READY REPORT FLOW

This replacement pack removes OTP login and uses password authentication.
It also adds:
- duplicate monthly-period submission protection per staff member
- Google Drive Shared Drive support
- automatic BHC-DTP-Reporting/<year>/<month> folders
- unique temporary upload files
- Drive-file cleanup if database persistence fails
- report review fields: status, reviewedBy, reviewedAt, reviewComment
- validated report statuses

REPLACE THESE PROJECT FILES:
frontend/src/App.jsx
backend/app.py
backend/services/google_drive.py
backend/services/drive_database.py

The remaining frontend source files are included unchanged for convenience.

DO NOT copy credentials from any archive. Keep these files local:
backend/credentials/oauth_client.json
backend/credentials/token.json
.env

LOCAL START:
1. CMD terminal:
   cd /d E:\Projects\BHC-DTP-Portal\backend
   python app.py

2. Second CMD terminal:
   cd /d E:\Projects\BHC-DTP-Portal\frontend
   npm.cmd run dev

3. Open the Vite URL, normally http://localhost:5177/

The Google Shared Drive root folder ID remains GOOGLE_DRIVE_FOLDER_ID in .env.
The first new report for e.g. August 2026 will be stored under:
BHC-DTP-Reporting/2026/August/

IMPORTANT:
The existing Google Drive database.json remains the source of truth. Do not run
setup_database.py or any script that overwrites database.json unless you intend
to reset/replace the Drive database.
