
import { useMemo } from "react";

/* =========================================================
   SORTED ALERTS HOOK

   Sorts backend alert incidents from newest to oldest.
   ========================================================= */

export default function useSortedAlerts(incidentAlerts) {
  const currentAlerts = useMemo(() => {
    return [...incidentAlerts].sort(
      (a, b) =>
        new Date(b.detected_at).getTime() -
        new Date(a.detected_at).getTime()
    );
  }, [incidentAlerts]);

  return currentAlerts;
}
