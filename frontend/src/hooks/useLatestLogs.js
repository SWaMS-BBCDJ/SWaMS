
import { useMemo } from "react";
import {
  getParameterStatus,
  getOverallStatus,
} from "../utils/waterQualityUtils";

/* =========================================================
   LATEST LOGS HOOK

   Sorts filtered historical readings from newest to oldest
   and calculates the overall status of each record.
   ========================================================= */

export default function useLatestLogs({
  filteredReadings,
  thresholds,
}) {
  const latestLogs = useMemo(() => {
    return [...filteredReadings]
      .sort((a, b) => {
        return (
          new Date(b.recordedAt).getTime() -
          new Date(a.recordedAt).getTime()
        );
      })
      .map((reading) => {
        const statuses = [
          getParameterStatus("ph", reading.ph, thresholds?.ph),

          getParameterStatus(
            "temperature",
            reading.temperature,
            thresholds?.temperature
          ),

          getParameterStatus(
            "turbidity",
            reading.turbidity,
            thresholds?.turbidity
          ),
        ];

        return {
          ...reading,
          status: getOverallStatus(statuses),
        };
      });
  }, [filteredReadings, thresholds]);

  return latestLogs;
}
