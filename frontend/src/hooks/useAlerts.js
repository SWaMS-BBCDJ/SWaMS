
import { useEffect, useState } from "react";
import { getAlerts } from "../services/api";

const POLL_INTERVAL = 30000;
const REQUEST_TIMEOUT = 30000;

export default function useAlerts({
  startDate,
  endDate,
  startTime,
  endTime,
}) {
  const [incidentAlerts, setIncidentAlerts] = useState([]);
  const [alertError, setAlertError] = useState("");

  useEffect(() => {
    let active = true;
    let timer = null;
    let controller = null;

    async function fetchIncidentAlerts() {
      controller = new AbortController();

      let timedOut = false;

      const timeout = setTimeout(() => {
        timedOut = true;
        controller?.abort();
      }, REQUEST_TIMEOUT);

      try {
        const data = await getAlerts(
          {
            startDate,
            endDate,
            startTime,
            endTime,
          },
          {
            signal: controller.signal,
          }
        );

        if (active) {
          setIncidentAlerts(
            Array.isArray(data.alerts) ? data.alerts : []
          );

          setAlertError("");
        }
      } catch (error) {
        if (active) {
          setAlertError(
            timedOut
              ? "Alerts request timed out."
              : error.message
          );
        }
      } finally {
        clearTimeout(timeout);

        if (active) {
          timer = setTimeout(
            fetchIncidentAlerts,
            POLL_INTERVAL
          );
        }
      }
    }

    fetchIncidentAlerts();

    return () => {
      active = false;
      clearTimeout(timer);
      controller?.abort();
    };
  }, [startDate, endDate, startTime, endTime]);

  return {
    incidentAlerts,
    alertError,
  };
}
