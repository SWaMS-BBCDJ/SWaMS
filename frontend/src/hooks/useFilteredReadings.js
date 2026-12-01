
import { useMemo } from "react";
import { getCalendarDateTime } from "../utils/dateTimeUtils";

/* =========================================================
   FILTERED READINGS HOOK

   Filters historical sensor readings using the selected
   date and time range.

   Uses Philippine Standard Time (Asia/Manila).
   ========================================================= */

export default function useFilteredReadings({
  readings,
  startDate,
  endDate,
  startTime,
  endTime,
}) {
  const filteredReadings = useMemo(() => {
    const hasDateOrTimeFilter =
      startDate || endDate || startTime || endTime;

    // Default view: latest 30 days.
    if (!hasDateOrTimeFilter) {
      const todayParts = new Intl.DateTimeFormat("en-CA", {
        timeZone: "Asia/Manila",
        year: "numeric",
        month: "2-digit",
        day: "2-digit",
      }).formatToParts(new Date());

      const getPart = (type) =>
        todayParts.find((part) => part.type === type)?.value || "";

      const today = `${getPart("year")}-${getPart("month")}-${getPart("day")}`;

      const todayDate = new Date(`${today}T00:00:00Z`);
      todayDate.setUTCDate(todayDate.getUTCDate() - 29);

      const thirtyDaysAgo = todayDate.toISOString().slice(0, 10);

      const startBound = `${thirtyDaysAgo}T00:00:00`;
      const endBound = `${today}T23:59:59`;

      return readings.filter((reading) => {
        const timestamp = getCalendarDateTime(reading.recordedAt);

        return (
          !!timestamp &&
          timestamp >= startBound &&
          timestamp <= endBound
        );
      });
    }

    // A selected date without a time includes the entire day.
    const startBound = startDate
      ? `${startDate}T${startTime || "00:00"}:00`
      : "";

    const endBound = endDate
      ? `${endDate}T${endTime || "23:59"}:59`
      : "";

    return readings.filter((reading) => {
      const timestamp = getCalendarDateTime(reading.recordedAt);

      return (
        !!timestamp &&
        (!startBound || timestamp >= startBound) &&
        (!endBound || timestamp <= endBound)
      );
    });
  }, [readings, startDate, endDate, startTime, endTime]);

  return filteredReadings;
}
