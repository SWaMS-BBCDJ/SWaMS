
import "../styles/StatusBanner.css";

function StatusBanner({ status, parameterStatuses = [] }) {
  const normalizedStatus = String(status || "")
    .trim()
    .toUpperCase();

  let statusClass = "unknown-status";
  let displayStatus = "NOT EVALUATED";
  let subtext = "";

  const dangerCount = parameterStatuses.filter(
    (parameter) =>
      String(parameter.status || "").toUpperCase() === "DANGER"
  ).length;

  const warningCount = parameterStatuses.filter(
    (parameter) =>
      String(parameter.status || "").toUpperCase() === "WARNING"
  ).length;

  if (normalizedStatus === "SAFE") {
    statusClass = "safe-status";
    displayStatus = "SAFE";
    subtext = "3 of 3 parameters in normal condition";
  } else if (normalizedStatus === "WARNING") {
    statusClass = "warning-status";
    displayStatus = "WARNING";
    subtext = `${warningCount} of 3 parameters in warning condition`;
  } else if (normalizedStatus === "DANGER") {
    statusClass = "danger-status";
    displayStatus = "DANGER";
    subtext = `${dangerCount} of 3 parameters in critical condition`;
  }

  return (
    <section className="safe-container">
      <div className={`safe-box ${statusClass}`}>
        <div className="status-banner-content">
          <span className="status-title">{displayStatus}</span>
          {subtext && (
            <small className="status-subtext">{subtext}</small>
          )}
        </div>
      </div>
    </section>
  );
}

export default StatusBanner;
