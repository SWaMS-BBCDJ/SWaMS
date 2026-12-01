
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
      <label>FILTER DATE AND TIME</label>

      <div className="date-filter-fields">
        <div>
          <label htmlFor="start-date">Start Date</label>
          <input
            id="start-date"
            type="date"
            value={startDate}
            onChange={(e) => onStartDateChange(e.target.value)}
          />
        </div>

        <div>
          <label htmlFor="start-time">Start Time</label>
          <input
            id="start-time"
            type="time"
            value={startTime}
            onChange={(e) => onStartTimeChange(e.target.value)}
          />
        </div>

        <div>
          <label htmlFor="end-date">End Date</label>
          <input
            id="end-date"
            type="date"
            value={endDate}
            onChange={(e) => onEndDateChange(e.target.value)}
          />
        </div>

        <div>
          <label htmlFor="end-time">End Time</label>
          <input
            id="end-time"
            type="time"
            value={endTime}
            onChange={(e) => onEndTimeChange(e.target.value)}
          />
        </div>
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
