import { useEffect, useState } from "react";
import { getReadingHistory } from "../services/api";

/* =========================================================
   SENSOR READINGS HOOK
   Fetches historical sensor readings every 10 seconds.
   ========================================================= */

export default function useSensorReadings() {
  const [readings, setReadings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;

    async function fetchReadings() {
      try {
        const data = await getReadingHistory();

        if (!Array.isArray(data)) {
          throw new Error("Invalid backend response.");
        }

        if (!active) return;

        const normalizedReadings = data
          .map((reading) => ({
            ...reading,
            recordedAt:
              reading.t ??
              reading.timestamp ??
              reading.recordedAt ??
              reading.recorded_at ??
              reading.created_at ??
              null,
          }))
          .filter((reading) => reading.recordedAt)
          .sort(
            (a, b) =>
              new Date(a.recordedAt).getTime() -
              new Date(b.recordedAt).getTime()
          );

        setReadings(normalizedReadings);
        setError("");
      } catch (error) {
        if (active) {
          setError(
            "Unable to retrieve sensor readings: " + error.message
          );
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }

    // Fetch immediately when dashboard opens.
    fetchReadings();

    // Refresh every 10 seconds.
    const timer = setInterval(fetchReadings, 10000);

    return () => {
      active = false;
      clearInterval(timer);
    };
  }, []);

  return {
    readings,
    loading,
    error,
  };
}