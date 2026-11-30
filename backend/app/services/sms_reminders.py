from datetime import datetime, timedelta, timezone

from sqlalchemy import or_

from app import db
from app.models import AlertIncident, IncidentParameter, SMSCommand, User


REMINDER_INTERVAL_MINUTES = 10
ACK_COOLDOWN_MINUTES = 60



def check_sms_reminders():

    now = datetime.now(timezone.utc).replace(tzinfo=None)

    incidents = AlertIncident.query.filter_by(
        status="ACTIVE"
    ).all()

    operator = User.query.filter_by(role="operator").first()

    if not operator or not operator.mobile_number:
        print("SMS REMINDERS SKIPPED: Operator mobile number missing.")
        return

    units = {
        "ph": "",
        "temperature": " C",
        "turbidity": " NTU",
    }

    parameter_names = {
        "ph": "pH",
        "temperature": "Temperature",
        "turbidity": "Turbidity",
    }

    for incident in incidents:

        critical_parameters = IncidentParameter.query.filter_by(
            incident_id=incident.id,
            severity="CRITICAL",
            recovered_at=None,
        ).all()

        if not critical_parameters:
            continue

        acknowledged = incident.acknowledged_at is not None

        interval_minutes = (
            ACK_COOLDOWN_MINUTES
            if acknowledged
            else REMINDER_INTERVAL_MINUTES
        )

        interval = timedelta(minutes=interval_minutes)

        latest_command = SMSCommand.query.filter(
            SMSCommand.incident_id == incident.id,
            or_(
                SMSCommand.message.like("SWaMS ALERT:%"),
                SMSCommand.message.like("SWaMS CRITICAL REMINDER:%"),
            ),
        ).order_by(
            SMSCommand.created_at.desc(),
            SMSCommand.id.desc(),
        ).first()

        if latest_command is None:
            continue

        # Do not create another command while one is waiting or sending.
        if latest_command.status in ("PENDING", "SENDING"):
            continue

        is_initial_alert = latest_command.message.startswith(
            "SWaMS ALERT:"
        )

        is_reminder = latest_command.message.startswith(
            "SWaMS CRITICAL REMINDER:"
        )

        # Verify whether an initial alert was successfully submitted.
        initial_alert_sent = SMSCommand.query.filter(
            SMSCommand.incident_id == incident.id,
            SMSCommand.message.like("SWaMS ALERT:%"),
            SMSCommand.status == "SENT",
            SMSCommand.sent_at.isnot(None),
        ).first()

        # Never process or retry a reminder without a successful initial alert.
        if is_reminder and initial_alert_sent is None:
            print(
                f"REMINDER SKIPPED: No successful initial alert "
                f"for INC-{incident.id:03d}"
            )
            continue

        # Build a fresh initial alert using the latest critical reading.
        def build_initial_alert():

            parameter = critical_parameters[0]
            key = parameter.parameter.lower()

            name = parameter_names.get(key, parameter.parameter)
            unit = units.get(key, "")
            direction = parameter.direction.lower()

            cause = (
                f"{name} is {direction} "
                f"({parameter.latest_value:g}{unit})"
            )

            return (
                f"SWaMS ALERT: INC-{incident.id:03d}\n"
                f"STATUS: CRITICAL\n"
                f"{cause}\n"
                f"Please check the dashboard. "
                f"Reply ACK INC-{incident.id:03d} to acknowledge."
            )

        # Build a fresh reminder using the latest critical readings.
        def build_reminder():

            condition_lines = []

            for parameter in critical_parameters:

                key = parameter.parameter.lower()
                name = parameter_names.get(key, parameter.parameter)
                unit = units.get(key, "")

                condition_lines.append(
                    f"{name}: {parameter.latest_value:g}{unit} "
                    f"({parameter.direction.upper()})"
                )

            return (
                f"SWaMS CRITICAL REMINDER: "
                f"INC-{incident.id:03d} is still active\n"
                + "\n".join(condition_lines)
                + "\nPlease check the dashboard."
            )

        # Handle failed SMS commands.
        if latest_command.status == "FAILED":

            # An immediate retry also failed.
            if latest_command.is_immediate_retry:

                failure_time = (
                    latest_command.failed_at
                    or latest_command.created_at
                )

                if failure_time is None:
                    continue

                # Initial alert: create a fresh initial alert immediately.
                if is_initial_alert:

                    new_command = SMSCommand(
                        incident_id=incident.id,
                        command_type="ALERT",
                        phone_number=operator.mobile_number,
                        message=build_initial_alert(),
                        status="PENDING",
                        is_immediate_retry=False,
                    )

                    db.session.add(new_command)

                    print(
                        f"NEW INITIAL ALERT QUEUED AFTER FAILED RETRY: "
                        f"INC-{incident.id:03d}"
                    )

                    continue

                # Reminder: wait until the next reminder interval.
                if is_reminder:

                    reminder_due_at = failure_time + interval

                    if now < reminder_due_at:
                        continue

                    new_command = SMSCommand(
                        incident_id=incident.id,
                        command_type="REMINDER",
                        phone_number=operator.mobile_number,
                        message=build_reminder(),
                        status="PENDING",
                        is_immediate_retry=False,
                    )

                    db.session.add(new_command)

                    print(
                        f"FRESH REMINDER QUEUED AFTER FAILED RETRY: "
                        f"INC-{incident.id:03d} "
                        f"ACKNOWLEDGED={acknowledged}"
                    )

                    continue

            # Older failed record without an immediate retry.
            # Queue only one immediate retry of the same message.
            retry_command = SMSCommand(
                incident_id=incident.id,
                command_type=latest_command.command_type,
                phone_number=latest_command.phone_number,
                message=latest_command.message,
                status="PENDING",
                is_immediate_retry=True,
            )

            db.session.add(retry_command)

            print(
                f"IMMEDIATE SMS RETRY QUEUED: "
                f"INC-{incident.id:03d}"
            )

            continue

        # Only successful SMS commands can start the reminder timer.
        if latest_command.status != "SENT":
            continue

        if latest_command.sent_at is None:
            continue

        reminder_due_at = latest_command.sent_at + interval

        # If acknowledged, respect the one-hour cooldown from ACK time.
        if acknowledged:
            ack_due_at = incident.acknowledged_at + interval
            reminder_due_at = max(reminder_due_at, ack_due_at)

        if now < reminder_due_at:
            continue

        # A reminder must have a successfully submitted initial alert.
        if initial_alert_sent is None:
            print(
                f"REMINDER SKIPPED: No successful initial alert "
                f"for INC-{incident.id:03d}"
            )
            continue

        # Queue a new reminder only after a successful initial alert
        # or successful previous reminder.
        reminder = SMSCommand(
            incident_id=incident.id,
            command_type="REMINDER",
            phone_number=operator.mobile_number,
            message=build_reminder(),
            status="PENDING",
            is_immediate_retry=False,
        )

        db.session.add(reminder)

        print(
            f"CRITICAL REMINDER QUEUED: "
            f"INC-{incident.id:03d} "
            f"ACKNOWLEDGED={acknowledged}"
        )

    db.session.commit()

