from services.drive_database import (
    read_database,
    update_database
)


def get_all_reports():

    database = read_database()

    return database.get("reports", [])


def get_report_by_id(report_id):

    reports = get_all_reports()

    for report in reports:

        if report.get("id") == report_id:
            return report

    return None


def update_report(report_id, changes):

    database = read_database()

    reports = database.get("reports", [])

    for index, report in enumerate(reports):

        if report.get("id") == report_id:

            updated_report = {
                **report,
                **changes
            }

            reports[index] = updated_report

            database["reports"] = reports

            update_database(database)

            return updated_report

    return None


def delete_report(report_id):

    database = read_database()

    reports = database.get("reports", [])

    original_count = len(reports)

    reports = [
        report
        for report in reports
        if report.get("id") != report_id
    ]

    if len(reports) == original_count:
        return False

    database["reports"] = reports

    update_database(database)

    return True