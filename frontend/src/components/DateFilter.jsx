
import DateTimePicker from "./DateTimePicker";

/* =========================================================
   DATE AND TIME FILTER

   Uses custom SWaMS date and time pickers.
   Preserves standard date and time values.
   ========================================================= */

function DateFilter({
  startDate,
  endDate,
  startTime,
  endTime,
  onStartDateChange,
  onEndDateChange,
  onStartTimeChange,
  onEndTimeChange,
  onClear,
}) {
  return (
    <div className="date-filter">

      <div className="date-filter-heading">
        FILTER DATE AND TIME
      </div>

      <div className="date-filter-fields">

        <DateTimePicker
          id="start-date"
          label="Start Date"
          type="date"
          value={startDate}
          onChange={onStartDateChange}
        />

        <DateTimePicker
          id="start-time"
          label="Start Time"
          type="time"
          value={startTime}
          onChange={onStartTimeChange}
        />

        <DateTimePicker
          id="end-date"
          label="End Date"
          type="date"
          value={endDate}
          onChange={onEndDateChange}
        />

        <DateTimePicker
          id="end-time"
          label="End Time"
          type="time"
          value={endTime}
          onChange={onEndTimeChange}
        />

      </div>

      {(startDate || endDate || startTime || endTime) && (
        <button
          type="button"
          className="clear-filter-button"
          onClick={onClear}
        >
          Clear Filter
        </button>
      )}

    </div>
  );
}

export default DateFilter;
