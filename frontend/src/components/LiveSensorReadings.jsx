
import MetricCard from "./MetricCard";

/* =========================================================
   LIVE SENSOR READINGS COMPONENT

   Displays the latest pH, temperature, and turbidity values
   with their calculated water-quality statuses.
   ========================================================= */

function LiveSensorReadings({
  liveReading,
  liveError,
  phStatus,
  temperatureStatus,
  turbidityStatus,
}) {
  return (
    <section className="live-readings">

      {liveError && (
        <p role="alert">
          {liveError}
        </p>
      )}

      <h2 className="section-heading">
        LIVE SENSOR READINGS
      </h2>

      <div className="status-grid">

        <MetricCard
          title="PH"
          value={
            liveReading?.ph == null
              ? "--"
              : Number(liveReading.ph).toFixed(2)
          }
          status={phStatus}
        />

        <MetricCard
          title="TEMPERATURE"
          value={
            liveReading?.temperature == null
              ? "--"
              : Number(liveReading.temperature).toFixed(1)
          }
          unit="°C"
          status={temperatureStatus}
        />

        <MetricCard
          title="TURBIDITY"
          value={
            liveReading?.turbidity == null
              ? "--"
              : Number(liveReading.turbidity).toFixed(1)
          }
          unit="NTU"
          status={turbidityStatus}
        />

      </div>
    </section>
  );
}

export default LiveSensorReadings;
