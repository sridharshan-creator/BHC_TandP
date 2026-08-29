from services.drive_database import (
    read_database,
    update_database
)


print("Reading database from Google Drive...")

database = read_database()

print("Database loaded successfully.")

for staff in database.get("staff", []):

    if staff.get("id") == "joel":

        staff["email"] = (
            "ijacksparrowoffcial@gmail.com"
        )

        staff["username"] = (
            "ijacksparrowoffcial@gmail.com"
        )

        print(
            "Updated Joel's testing email."
        )


update_database(database)

print("")
print("Database updated successfully!")
print("Testing email:")
print("ijacksparrowoffcial@gmail.com")