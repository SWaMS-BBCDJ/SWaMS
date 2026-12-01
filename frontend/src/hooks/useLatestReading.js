import { useEffect, useState } from "react";
import { getLatestReading } from "../services/api";

/* =========================================================
   LATEST SENSOR READING HOOK

   Fetches the latest live sensor reading every 5 seconds.
   Checks whether readings are still being received.
   ========================================================= */

export default function useLatestReading() {
  const [latestLiveReading, setLatestLiveReading] = useState(null);
  const [liveError, setLiveError] = useState("");

  useEffect(() => {
    let active = true;

    async function fetchLatestReading() {
      try {
        const data = await getLatestReading();

        if (active) {
          setLatestLiveReading(data);
          setLiveError("");
        }
      } catch (error) {
        if (active) {
          setLiveError(error.message);
        }
      }
    }

    // Fetch immediately when the dashboard opens.
    fetchLatestReading();

    // Refresh every 5 seconds.
    const timer = setInterval(fetchLatestReading, 5000);

    return () => {
      active = false;
      clearInterval(timer);
    };
  }, []);

  // Calculate how old the latest reading is.
  const latestReadingAge = latestLiveReading?.timestamp
    ? Date.now() - new Date(latestLiveReading.timestamp).getTime()
    : Infinity;

  // A reading received within 30 seconds is considered live.
  const isReceivingReadings =
    Number.isFinite(latestReadingAge) &&
    latestReadingAge >= 0 &&
    latestReadingAge <= 30000;

  const latestReadingStatus = isReceivingReadings
    ? "receiving"
    : "not-receiving";

  return {
    latestLiveReading,
    liveError,
    isReceivingReadings,
    latestReadingStatus,
  };
}