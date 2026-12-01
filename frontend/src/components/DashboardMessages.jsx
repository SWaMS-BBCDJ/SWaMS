/* =========================================================
   DASHBOARD MESSAGES COMPONENT

   Displays loading, error, threshold, and empty-reading
   messages on the dashboard.
   ========================================================= */

function DashboardMessages({
  loading,
  error,
  thresholdError,
  readings,
}) {
  return (
    <>
      {loading && (
        <p>Loading water-quality readings...</p>
      )}

      {error && (
        <p role="alert">
          {error}
        </p>
      )}

      {thresholdError && (
        <p role="alert">
          Unable to load thresholds: {thresholdError}
        </p>
      )}

      {!loading && !error && readings.length === 0 && (
        <p>No readings have been recorded yet.</p>
      )}
    </>
  );
}

export default DashboardMessages;