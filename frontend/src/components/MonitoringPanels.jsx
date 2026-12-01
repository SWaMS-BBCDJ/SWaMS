import Alerts from "./Alerts";
import LogsTable from "./LogsTable";

/* =========================================================
   MONITORING PANELS COMPONENT

   Displays the historical reading logs and alert incidents.
   ========================================================= */

function MonitoringPanels({
  latestLogs,
  currentAlerts,
  alertError,
}) {
  return (
    <div className="monitoring-column">

      <div className="panel dashboard-logs-panel">

        <div className="panel-header">

          <h2 className="panel-title">
            LOGS
          </h2>

          <span className="panel-count">
            {latestLogs.length} RECORDS
          </span>

        </div>

        <LogsTable readings={latestLogs} />

        {latestLogs.length === 0 && (
          <p className="filter-empty-message">
            No logs found for the selected date range.
          </p>
        )}

      </div>

      <div className="panel dashboard-alerts-panel">

        <div className="panel-header">

          <h2 className="panel-title">
            ALERTS
          </h2>

          <span className="panel-count">
            {currentAlerts.length} ALERTS
          </span>

        </div>

        {alertError && (
          <p role="alert">
            Unable to retrieve alerts: {alertError}
          </p>
        )}

        <Alerts alerts={currentAlerts} />

        {currentAlerts.length === 0 && (
          <p className="filter-empty-message">
            No alerts found for the selected date range.
          </p>
        )}

      </div>

    </div>
  );
}

export default MonitoringPanels;