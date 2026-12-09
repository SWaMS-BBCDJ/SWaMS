
import "../styles/StatusBanner.css";

function StatusBanner({ status, isConnected, dangerParameters = [] }) {
  const normalizedStatus = String(status || "")
    .trim()
    .toUpperCase();

  let statusClass = "unknown-status";
  let displayStatus = "NOT EVALUATED";

  if (normalizedStatus === "SAFE") {
    statusClass = "safe-status";
    displayStatus = "SAFE";
  } else if (normalizedStatus === "WARNING") {
    statusClass = "warning-status";
    displayStatus = "WARNING";
  } else if (normalizedStatus === "DANGER") {
    statusClass = "danger-status";
    displayStatus = "DANGER";
  }

  const parameterText = dangerParameters
    .map((parameter) =>
      typeof parameter === "string"
        ? parameter
        : parameter.label
    )
    .filter(Boolean)
    .join(" • ");

  return (
    <section className="safe-container">
      <div className={`safe-box ${statusClass}`}>
        <div className="status-banner-content">
          <span>{displayStatus}</span>

          {normalizedStatus === "DANGER" &&
            parameterText && (
              <small className="status-subtext">
                {parameterText}
              </small>
            )}
        </div>
      </div>
    </section>
  );
}

export default StatusBanner;
