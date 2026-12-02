
import { useEffect, useState } from "react";
import { getReadingHistory } from "../services/api";

const POLL_INTERVAL = 60000;
const REQUEST_TIMEOUT = 30000;

export default function useSensorReadings() {
  const [readings, setReadings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    let timer = null;
    let controller = null;

    async function fetchReadings() {
      controller = new AbortController();

      let timedOut = false;

      const timeout = setTimeout(() => {
        timedOut = true;
        controller?.abort();
      }, REQUEST_TIMEOUT);

      try {
        const data = await getReadingHistory({
          signal: controller.signal,
        });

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
            timedOut
              ? "Unable to retrieve sensor readings: request timed out."
              : "Unable to retrieve sensor readings: " + error.message
          );
        }
      } finally {
        clearTimeout(timeout);

        if (active) {
          setLoading(false);

          timer = setTimeout(
            fetchReadings,
            POLL_INTERVAL
          );
        }
      }
    }

    fetchReadings();

    return () => {
      active = false;
      clearTimeout(timer);
      controller?.abort();
    };
  }, []);

  return {
    readings,
    loading,
    error,
  };
}
