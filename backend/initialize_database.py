from dotenv import load_dotenv

from services.drive_database import (
    get_database_file,
    create_database_file
)


load_dotenv()


print("Checking Google Drive...")


try:

    existing_file = get_database_file()

    if existing_file:

        print("database.json already exists in Google Drive.")
        print("File ID:", existing_file["id"])
        print("File name:", existing_file["name"])
        print("No changes were made.")

    else:

        print("database.json not found.")
        print("Uploading initial database.json...")

        uploaded_file = create_database_file()

        print("Database uploaded successfully!")
        print("File ID:", uploaded_file["id"])
        print("File name:", uploaded_file["name"])

except Exception as e:

    print()
    print("Database initialization failed.")
    print("Error:", str(e))