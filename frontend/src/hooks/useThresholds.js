import { useEffect, useState } from "react";
import { getThresholds } from "../services/api";

/* =========================================================
   SENSOR THRESHOLDS HOOK

   Fetches the configured sensor thresholds when the
   dashboard loads.
   ========================================================= */

export default function useThresholds() {
  const [thresholds, setThresholds] = useState(null);
  const [thresholdError, setThresholdError] = useState("");

  useEffect(() => {
    let active = true;

    async function fetchThresholds() {
      try {
        const data = await getThresholds();

        console.log(
          "THRESHOLDS FROM BACKEND:",
          JSON.stringify(data, null, 2)
        );

        if (active) {
          setThresholds(data);
          setThresholdError("");
        }
      } catch (error) {
        if (active) {
          setThresholdError(error.message);
        }
      }
    }

    fetchThresholds();

    return () => {
      active = false;
    };
  }, []);

  return {
    thresholds,
    thresholdError,
  };
}