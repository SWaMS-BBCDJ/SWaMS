
from datetime import datetime, timedelta, timezone

from app import db
from app.models import AlertIncident, IncidentParameter, SMSCommand, User


REMINDER_INTERVAL_MINUTES = 10
FAILED_SMS_RETRY_MINUTES = 10
ACK_COOLDOWN_MINUTES = 60


def check_sms_reminders():
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    incidents = AlertIncident.query.filter_by(status="ACTIVE").all()

    operator = User.query.filter_by(role="operator").first()

    if not operator or not operator.mobile_number:
        return

    for incident in incidents:

        critical_parameters = IncidentParameter.query.filter_by(
            incident_id=incident.id,
            severity="CRITICAL",
            recovered_at=None,
        ).all()

        if not critical_parameters:
            continue

        cooldown_ends = None

        if incident.acknowledged_at is not None:
            cooldown_ends = (
                incident.acknowledged_at
                + timedelta(minutes=ACK_COOLDOWN_MINUTES)
            )

            if now < cooldown_ends:
                continue

        # Get the most recently created SMS command for this incident.
        latest_command = SMSCommand.query.filter_by(
            incident_id=incident.id
        ).order_by(
            SMSCommand.created_at.desc(),
            SMSCommand.id.desc(),
        ).first()

        if latest_command is None:
            continue

        # Do not create another command while one is awaiting delivery.
        if latest_command.status in ("PENDING", "SENDING"):
            continue

        # RETRY: Repeat a failed SMS after 10 minutes.
        if latest_command.status == "FAILED":

            if latest_command.created_at is None:
                continue

            retry_due_at = (
                latest_command.created_at
                + timedelta(minutes=FAILED_SMS_RETRY_MINUTES)
            )

            # Respect the ACK cooldown and wait 10 more minutes afterward.
            if cooldown_ends is not None:
                retry_due_at = max(
                    retry_due_at,
                    cooldown_ends
                    + timedelta(minutes=REMINDER_INTERVAL_MINUTES),
                )

            if now < retry_due_at:
                continue

            retry_command = SMSCommand(
                incident_id=incident.id,
                phone_number=latest_command.phone_number,
                message=latest_command.message,
                status="PENDING",
            )

            db.session.add(retry_command)

            print(
                f"FAILED SMS RETRY QUEUED: INC-{incident.id:03d}"
            )

            continue

        # Normal reminder schedule after a successful SMS.
        if latest_command.status != "SENT":
            continue

        if latest_command.sent_at is None:
            continue

        reminder_due_at = (
            latest_command.sent_at
            + timedelta(minutes=REMINDER_INTERVAL_MINUTES)
        )

        if cooldown_ends is not None:
            reminder_due_at = max(
                reminder_due_at,
                cooldown_ends
                + timedelta(minutes=REMINDER_INTERVAL_MINUTES),
            )

        if now < reminder_due_at:
            continue

        message = (
            f"SWaMS CRITICAL REMINDER: Incident INC-{incident.id:03d} "
            "is still active. Check the SWaMS dashboard."
        )

        reminder = SMSCommand(
            incident_id=incident.id,
            phone_number=operator.mobile_number,
            message=message,
            status="PENDING",
        )

        db.session.add(reminder)

        print(
            f"CRITICAL REMINDER QUEUED: INC-{incident.id:03d}"
        )

    db.session.commit()
