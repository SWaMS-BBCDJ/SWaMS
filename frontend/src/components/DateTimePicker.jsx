
import { useEffect, useRef, useState } from "react";

/* =========================================================
   CUSTOM SWaMS DATE AND TIME PICKER

   Supports:
   - Custom calendar
   - Custom 12-hour time selector
   - SWaMS styling
   - Standard date and time values
   ========================================================= */

function DateTimePicker({ id, label, type, value, onChange }) {
  const [isOpen, setIsOpen] = useState(false);

  const rootRef = useRef(null);

  const today = new Date();

  const selectedDate = value && type === "date"
    ? (() => {
        const [year, month, day] = value.split("-").map(Number);
        return new Date(year, month - 1, day);
      })()
    : null;

  const [calendarMonth, setCalendarMonth] = useState(
    selectedDate || today
  );

  const [selectedHour, setSelectedHour] = useState(12);
  const [selectedMinute, setSelectedMinute] = useState(0);
  const [selectedPeriod, setSelectedPeriod] = useState("AM");

  useEffect(() => {
    if (!isOpen) return;

    function handleOutsideClick(event) {
      if (
        rootRef.current &&
        !rootRef.current.contains(event.target)
      ) {
        setIsOpen(false);
      }
    }

    function handleEscape(event) {
      if (event.key === "Escape") {
        setIsOpen(false);
      }
    }

    document.addEventListener("mousedown", handleOutsideClick);
    document.addEventListener("keydown", handleEscape);

    return () => {
      document.removeEventListener("mousedown", handleOutsideClick);
      document.removeEventListener("keydown", handleEscape);
    };
  }, [isOpen]);

  function openPicker() {
    if (type === "date") {
      if (value) {
        const [year, month, day] = value.split("-").map(Number);
        setCalendarMonth(new Date(year, month - 1, day));
      } else {
        setCalendarMonth(new Date());
      }
    }

    if (type === "time") {
      if (value) {
        const [hour, minute] = value.split(":").map(Number);

        setSelectedHour(hour % 12 || 12);
        setSelectedMinute(minute);
        setSelectedPeriod(hour >= 12 ? "PM" : "AM");
      } else {
        setSelectedHour(12);
        setSelectedMinute(0);
        setSelectedPeriod("AM");
      }
    }

    setIsOpen(true);
  }

  function formatDate(date) {
    const year = date.getFullYear();
    const month = String(date.getMonth() + 1).padStart(2, "0");
    const day = String(date.getDate()).padStart(2, "0");

    return `${year}-${month}-${day}`;
  }

  function formatDateDisplay(dateValue) {
    if (!dateValue) return "mm/dd/yyyy";

    const [year, month, day] = dateValue.split("-");

    return `${month}/${day}/${year}`;
  }

  function formatTimeDisplay(timeValue) {
    if (!timeValue) return "--:-- --";

    const [hour, minute] = timeValue.split(":").map(Number);

    const period = hour >= 12 ? "PM" : "AM";
    const displayHour = hour % 12 || 12;

    return `${String(displayHour).padStart(2, "0")}:${String(minute).padStart(2, "0")} ${period}`;
  }

  function selectDate(day) {
    const selected = new Date(
      calendarMonth.getFullYear(),
      calendarMonth.getMonth(),
      day
    );

    onChange(formatDate(selected));
    setIsOpen(false);
  }

  function changeMonth(amount) {
    setCalendarMonth(
      new Date(
        calendarMonth.getFullYear(),
        calendarMonth.getMonth() + amount,
        1
      )
    );
  }

  function confirmTime() {
    let hour = selectedHour % 12;

    if (selectedPeriod === "PM") {
      hour += 12;
    }

    const timeValue =
      `${String(hour).padStart(2, "0")}:` +
      `${String(selectedMinute).padStart(2, "0")}`;

    onChange(timeValue);
    setIsOpen(false);
  }

  const year = calendarMonth.getFullYear();
  const month = calendarMonth.getMonth();

  const firstDay = new Date(year, month, 1).getDay();
  const daysInMonth = new Date(year, month + 1, 0).getDate();

  const calendarDays = [
    ...Array(firstDay).fill(null),
    ...Array.from({ length: daysInMonth }, (_, index) => index + 1),
  ];

  const displayValue =
    type === "date"
      ? formatDateDisplay(value)
      : formatTimeDisplay(value);

  return (
    <div className="date-time-picker" ref={rootRef}>

      <label className="date-time-picker-label" htmlFor={id}>
        {label}
      </label>

      <button
        id={id}
        type="button"
        className={`date-time-picker-trigger ${isOpen ? "picker-active" : ""}`}
        onClick={() =>
          isOpen ? setIsOpen(false) : openPicker()
        }
        aria-haspopup="dialog"
        aria-expanded={isOpen}
      >
        <span className={value ? "picker-value" : "picker-placeholder"}>
          {displayValue}
        </span>

        <span className="picker-icon" aria-hidden="true">
          {type === "date" ? "▦" : "◷"}
        </span>
      </button>

      {isOpen && (
        <div className={`date-time-popup ${type}-popup`} role="dialog">

          {type === "date" && (
            <div className="custom-calendar">

              <div className="calendar-header">

                <button
                  type="button"
                  onClick={() => changeMonth(-1)}
                  aria-label="Previous month"
                >
                  ‹
                </button>

                <strong>
                  {calendarMonth.toLocaleDateString("en-US", {
                    month: "long",
                    year: "numeric",
                  })}
                </strong>

                <button
                  type="button"
                  onClick={() => changeMonth(1)}
                  aria-label="Next month"
                >
                  ›
                </button>

              </div>

              <div className="calendar-grid">

                {["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"].map(
                  (day) => (
                    <span className="calendar-weekday" key={day}>
                      {day}
                    </span>
                  )
                )}

                {calendarDays.map((day, index) => {
                  if (day === null) {
                    return (
                      <span
                        className="calendar-empty"
                        key={`empty-${index}`}
                      />
                    );
                  }

                  const dateValue = formatDate(
                    new Date(year, month, day)
                  );

                  const isSelected = value === dateValue;

                  const isToday =
                    formatDate(today) === dateValue;

                  return (
                    <button
                      type="button"
                      key={dateValue}
                      className={[
                        "calendar-day",
                        isSelected ? "selected" : "",
                        isToday ? "today" : "",
                      ].join(" ")}
                      onClick={() => selectDate(day)}
                    >
                      {day}
                    </button>
                  );
                })}

              </div>

              <div className="calendar-footer">
                <button
                  type="button"
                  onClick={() => {
                    onChange(formatDate(today));
                    setCalendarMonth(today);
                    setIsOpen(false);
                  }}
                >
                  Today
                </button>

                <button
                  type="button"
                  onClick={() => setIsOpen(false)}
                >
                  Close
                </button>
              </div>

            </div>
          )}

          {type === "time" && (
            <div className="custom-time-picker">

              <div className="time-picker-heading">
                SELECT TIME
              </div>

              <div className="time-columns">

                <div className="time-column">
                  <span>HOUR</span>

                  <div className="time-options">
                    {Array.from({ length: 12 }, (_, index) => index + 1).map(
                      (hour) => (
                        <button
                          type="button"
                          key={hour}
                          className={
                            selectedHour === hour ? "selected" : ""
                          }
                          onClick={() => setSelectedHour(hour)}
                        >
                          {String(hour).padStart(2, "0")}
                        </button>
                      )
                    )}
                  </div>
                </div>

                <div className="time-column">
                  <span>MINUTE</span>

                  <div className="time-options">
                    {Array.from({ length: 60 }, (_, index) => index).map(
                      (minute) => (
                        <button
                          type="button"
                          key={minute}
                          className={
                            selectedMinute === minute ? "selected" : ""
                          }
                          onClick={() => setSelectedMinute(minute)}
                        >
                          {String(minute).padStart(2, "0")}
                        </button>
                      )
                    )}
                  </div>
                </div>

                <div className="time-column period-column">
                  <span>PERIOD</span>

                  <div className="time-options">
                    {["AM", "PM"].map((period) => (
                      <button
                        type="button"
                        key={period}
                        className={
                          selectedPeriod === period ? "selected" : ""
                        }
                        onClick={() => setSelectedPeriod(period)}
                      >
                        {period}
                      </button>
                    ))}
                  </div>
                </div>

              </div>

              <div className="time-picker-footer">
                <button
                  type="button"
                  onClick={() => setIsOpen(false)}
                >
                  Cancel
                </button>

                <button
                  type="button"
                  className="time-confirm-button"
                  onClick={confirmTime}
                >
                  Apply
                </button>
              </div>

            </div>
          )}

        </div>
      )}

    </div>
  );
}

export default DateTimePicker;
