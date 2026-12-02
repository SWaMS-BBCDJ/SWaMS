
import { useEffect, useState } from "react";
import { getLatestReading } from "../services/api";

const POLL_INTERVAL = 15000;
const REQUEST_TIMEOUT = 30000;

export default function useLatestReading() {
  const [latestLiveReading, setLatestLiveReading] = useState(null);
  const [liveError, setLiveError] = useState("");

  useEffect(() => {
    let active = true;
    let timer = null;
    let controller = null;

    async function fetchLatestReading() {
      controller = new AbortController();

      let timedOut = false;

      const timeout = setTimeout(() => {
        timedOut = true;
        controller?.abort();
      }, REQUEST_TIMEOUT);

      try {
        const data = await getLatestReading({
          signal: controller.signal,
        });

        if (active) {
          setLatestLiveReading(data);
          setLiveError("");
        }
      } catch (error) {
        if (active) {
          setLiveError(
            timedOut
              ? "Latest reading request timed out."
              : error.message
          );
        }
      } finally {
        clearTimeout(timeout);

        // Schedule the next request only after
        // the previous request has finished.
        if (active) {
          timer = setTimeout(
            fetchLatestReading,
            POLL_INTERVAL
          );
        }
      }
    }

    fetchLatestReading();

    return () => {
      active = false;
      clearTimeout(timer);
      controller?.abort();
    };
  }, []);

  const latestReadingAge = latestLiveReading?.timestamp
    ? Date.now() - new Date(latestLiveReading.timestamp).getTime()
    : Infinity;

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
