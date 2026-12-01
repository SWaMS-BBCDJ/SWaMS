import HistoricalReadings from "./HistoricalReadings";

/* =========================================================
   HISTORICAL READINGS SECTION

   Displays the historical sensor chart and allows the user
   to switch between pH, turbidity, and temperature readings.
   ========================================================= */

function HistoricalReadingsSection({
  readings,
  thresholds,
  selectedParameter,
  onParameterChange,
}) {
  const chartLabels = {
    ph: "pH READINGS",
    turbidity: "TURBIDITY READINGS",
    temperature: "TEMPERATURE READINGS",
  };

  return (
    <div className="sensor-charts-column">
      <div className="sensor-chart-section">

        <div className="sensor-chart-header">

          <div className="sensor-chart-heading">
            <h2>HISTORICAL READINGS</h2>
          </div>

          <div className="sensor-selector">

            <button
              type="button"
              className={
                selectedParameter === "ph"
                  ? "active"
                  : ""
              }
              onClick={() => onParameterChange("ph")}
            >
              pH
            </button>

            <button
              type="button"
              className={
                selectedParameter === "turbidity"
                  ? "active"
                  : ""
              }
              onClick={() => onParameterChange("turbidity")}
            >
              Turbidity
            </button>

            <button
              type="button"
              className={
                selectedParameter === "temperature"
                  ? "active"
                  : ""
              }
              onClick={() => onParameterChange("temperature")}
            >
              Temperature
            </button>

          </div>
        </div>

        <HistoricalReadings
          readings={readings}
          parameter={selectedParameter}
          label={chartLabels[selectedParameter]}
          thresholds={thresholds?.[selectedParameter]}
        />

      </div>
    </div>
  );
}

export default HistoricalReadingsSection;