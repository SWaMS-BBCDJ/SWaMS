import { useState } from "react";

/* =========================================================
   DATE AND TIME FILTERS HOOK

   Manages the selected date and time range used by the
   historical readings, logs, and alerts.
   ========================================================= */

export default function useDateTimeFilters() {
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [startTime, setStartTime] = useState("");
  const [endTime, setEndTime] = useState("");

  function clearDateFilter() {
    setStartDate("");
    setEndDate("");
    setStartTime("");
    setEndTime("");
  }

  return {
    startDate,
    endDate,
    startTime,
    endTime,
    setStartDate,
    setEndDate,
    setStartTime,
    setEndTime,
    clearDateFilter,
  };
}