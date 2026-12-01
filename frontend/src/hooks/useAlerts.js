import { useEffect, useState } from "react";
import { getAlerts } from "../services/api";

/* =========================================================
   ALERTS HOOK

   Fetches alert incidents from the backend every 5 seconds.
   Supports date and time filtering.
   ========================================================= */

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

    async function fetchIncidentAlerts() {
      try {
        const data = await getAlerts({
          startDate,
          endDate,
          startTime,
          endTime,
        });

        if (active) {
          setIncidentAlerts(
            Array.isArray(data.alerts) ? data.alerts : []
          );

          setAlertError("");
        }
      } catch (error) {
        if (active) {
          setAlertError(error.message);
        }
      }
    }

    // Fetch immediately.
    fetchIncidentAlerts();

    // Refresh every 5 seconds.
    const timer = setInterval(fetchIncidentAlerts, 5000);

    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [startDate, endDate, startTime, endTime]);

  return {
    incidentAlerts,
    alertError,
  };
}