
import {
  getParameterStatus,
  getOverallStatus,
} from "../utils/waterQualityUtils";

/* =========================================================
   WATER QUALITY STATUS HOOK

   Calculates the status of the latest live sensor readings
   using the configured backend thresholds.
   ========================================================= */

export default function useWaterQualityStatus({
  liveReading,
  thresholds,
}) {
  const phStatus = getParameterStatus(
    "ph",
    liveReading?.ph,
    thresholds?.ph
  );

  const temperatureStatus = getParameterStatus(
    "temperature",
    liveReading?.temperature,
    thresholds?.temperature
  );

  const turbidityStatus = getParameterStatus(
    "turbidity",
    liveReading?.turbidity,
    thresholds?.turbidity
  );

  const overallStatus = getOverallStatus([
    phStatus,
    temperatureStatus,
    turbidityStatus,
  ]);

  return {
    phStatus,
    temperatureStatus,
    turbidityStatus,
    overallStatus,
  };
}
