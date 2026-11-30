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

        # Select only the incident's critical alert/reminder messages.
        latest_command = SMSCommand.query.filter(
            SMSCommand.incident_id == incident.id,
            or_(
                SMSCommand.message.like("SWaMS CRITICAL ALERT:%"),
                SMSCommand.message.like("SWaMS CRITICAL REMINDER:%"),
            ),
        ).order_by(
            SMSCommand.created_at.desc(),
            SMSCommand.id.desc(),
        ).first()

        if latest_command is None:
            continue

        # Never create another command while one is waiting or sending.
        if latest_command.status in ("PENDING", "SENDING"):
            continue

        interval_minutes = (
            ACK_COOLDOWN_MINUTES
            if acknowledged
            else REMINDER_INTERVAL_MINUTES
        )

        interval = timedelta(minutes=interval_minutes)

        # Handle failed attempts.
        if latest_command.status == "FAILED":

            # A failed immediate retry waits for the applicable interval.
            if latest_command.is_immediate_retry:

                failure_time = (
                    latest_command.failed_at
                    or latest_command.created_at
                )

                if failure_time is None:
                    continue

                retry_due_at = failure_time + interval

                if now < retry_due_at:
                    continue

                retry_command = SMSCommand(
                    incident_id=incident.id,
                    phone_number=latest_command.phone_number,
                    message=latest_command.message,
                    status="PENDING",
                    is_immediate_retry=False,
                )

                db.session.add(retry_command)

                print(
                    f"SCHEDULED FAILED SMS RETRY QUEUED: "
                    f"INC-{incident.id:03d} "
                    f"ACKNOWLEDGED={acknowledged}"
                )

                continue

            # Handles older failed records or failures not followed
            # by an immediate retry.
            retry_command = SMSCommand(
                incident_id=incident.id,
                phone_number=latest_command.phone_number,
                message=latest_command.message,
                status="PENDING",
                is_immediate_retry=True,
            )

            db.session.add(retry_command)

            print(
                f"IMMEDIATE SMS RETRY QUEUED BY SCHEDULER: "
                f"INC-{incident.id:03d}"
            )

            continue

        # Only successful SMS commands can start a normal reminder timer.
        if latest_command.status != "SENT":
            continue

        if latest_command.sent_at is None:
            continue

        reminder_due_at = latest_command.sent_at + interval

        # If ACK happened after the previous SMS, respect the ACK cooldown.
        if acknowledged:
            ack_due_at = incident.acknowledged_at + interval
            reminder_due_at = max(reminder_due_at, ack_due_at)

        if now < reminder_due_at:
            continue

        # Build reminder using the latest active critical parameters.
        condition_lines = []

        for parameter in critical_parameters:
            key = parameter.parameter.lower()
            name = parameter_names.get(key, parameter.parameter)
            unit = units.get(key, "")

            condition_lines.append(
                f"{name}: {parameter.latest_value:g}{unit} "
                f"({parameter.direction.upper()})"
            )

        message = (
            f"SWaMS CRITICAL REMINDER: INC-{incident.id:03d} is still active\n"
            + "\n".join(condition_lines)
            + "\nPlease check the dashboard.",
        )

        reminder = SMSCommand(
            incident_id=incident.id,
            phone_number=operator.mobile_number,
            message=message,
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