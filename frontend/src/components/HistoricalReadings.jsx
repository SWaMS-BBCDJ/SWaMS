
import "../styles/HistoricalReadings.css";
import { useMemo } from "react";

const MARGIN = { top: 14, right: 20, bottom: 55, left: 65 };
const TICK_COUNT = 4;

const WIDTH = 600;
const HEIGHT = 300;

const TIME_ZONE = "Asia/Manila";

function formatValue(value) {
  return Number.isInteger(value)
    ? String(value)
    : Number(value.toFixed(2));
}

function getPhilippineDateParts(date) {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: TIME_ZONE,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(date);

  const values = {};

  parts.forEach(({ type, value }) => {
    values[type] = value;
  });

  return {
    year: Number(values.year),
    month: Number(values.month),
    day: Number(values.day),
  };
}

function getPhilippineMidnightUtc(date) {
  const { year, month, day } = getPhilippineDateParts(date);

  return Date.UTC(year, month - 1, day) - 8 * 60 * 60 * 1000;
}

function formatTime(date) {
  return {
    date: date.toLocaleDateString("en-PH", {
      timeZone: TIME_ZONE,
      month: "short",
      day: "numeric",
    }),
    time: date.toLocaleTimeString("en-PH", {
      timeZone: TIME_ZONE,
      hour: "2-digit",
      minute: "2-digit",
      hour12: true,
    }),
  };
}

function HistoricalReadings({
  readings = [],
  parameter,
  label,
  thresholds = null,
}) {

  // Prepare and filter the latest 30 calendar days.
  const data = useMemo(() => {
    const today = new Date();

    const endTime =
      getPhilippineMidnightUtc(today) + 24 * 60 * 60 * 1000;

    const startTime = endTime - 30 * 24 * 60 * 60 * 1000;

    return readings
      .map((reading) => ({
        time: new Date(
          reading.recordedAt ??
          reading.timestamp ??
          reading.recorded_at ??
          reading.created_at ??
          reading.t
        ),
        value: Number(reading[parameter]),
      }))
      .filter(
        (item) =>
          Number.isFinite(item.value) &&
          !Number.isNaN(item.time.getTime()) &&
          item.time.getTime() >= startTime &&
          item.time.getTime() < endTime
      )
      .sort((a, b) => a.time - b.time);

  }, [readings, parameter]);

  // Dynamic Y-axis title.
  const axisLabel =
    parameter === "ph"
      ? "pH Level"
      : parameter === "temperature"
        ? "Temperature (°C)"
        : parameter === "turbidity"
          ? "Turbidity (NTU)"
          : "Sensor Reading";

  if (data.length === 0) {
    return (
      <div className="chart-panel">
        <div className="chart-label">{label}</div>
        <div className="chart-no-data">
          NO DATA AVAILABLE
        </div>
      </div>
    );
  }

  const width = WIDTH;
  const height = HEIGHT;

  const plotWidth =
    width - MARGIN.left - MARGIN.right;

  const plotHeight =
    height - MARGIN.top - MARGIN.bottom;

  // Convert configured thresholds into graph lines.
  // safe_min / safe_max = warning boundaries.
  // warning_min / warning_max = danger boundaries.

  const thresholdLines = [
    {
      key: "warning-lower",
      value: thresholds?.safe_min,
      label: "LOW WARNING",
      color: "#F59E0B",
    },
    {
      key: "warning-upper",
      value: thresholds?.safe_max,
      label: "HIGH WARNING",
      color: "#F59E0B",
    },
    {
      key: "danger-lower",
      value: thresholds?.warning_min,
      label: "LOW DANGER",
      color: "#DC2626",
    },
    {
      key: "danger-upper",
      value: thresholds?.warning_max,
      label: "HIGH DANGER",
      color: "#DC2626",
    },
  ].filter(
    (line) =>
      line.value !== null &&
      line.value !== undefined &&
      line.value !== "" &&
      Number.isFinite(Number(line.value))
  ).map((line) => ({
    ...line,
    value: Number(line.value),
  }));

  // Include thresholds in the Y-axis calculation.
  // This ensures that all threshold lines remain visible,
  // even when historical readings do not reach them.

  const values = [
    ...data.map((item) => item.value),
    ...thresholdLines.map((line) => line.value),
  ];

  let min = Math.min(...values);
  let max = Math.max(...values);

  const pad =
    min === max
      ? Math.abs(min) * 0.1 || 1
      : (max - min) * 0.1;

  min -= pad;
  max += pad;

  const range = max - min;

  const getY = (value) =>
    MARGIN.top +
    plotHeight -
    ((value - min) / range) * plotHeight;

  // Calculate X-axis using actual timestamps.
  const startTime = data[0].time.getTime();
  const endTime = data[data.length - 1].time.getTime();

  const timeSpan = endTime - startTime;

  const getX = (time) =>
    data.length === 1 || timeSpan === 0
      ? MARGIN.left + plotWidth / 2
      : MARGIN.left +
        ((time.getTime() - startTime) / timeSpan) *
          plotWidth;

  // Generate historical chart points.
  const points = data
    .map(
      (item) =>
        `${getX(item.time)},${getY(item.value)}`
    )
    .join(" ");

  // Generate Y-axis ticks.
  const yTicks = Array.from(
    { length: TICK_COUNT },
    (_, i) => min + (range * i) / (TICK_COUNT - 1)
  );

  // Generate distinct X-axis labels.
  const labelIndices =
    data.length === 1
      ? [0]
      : [
          0,
          Math.floor((data.length - 1) / 2),
          data.length - 1,
        ];

  const xLabels = [];
  const usedLabels = new Set();

  labelIndices.forEach((index) => {
    const item = data[index];
    const formatted = formatTime(item.time);
    const uniqueKey = `${formatted.date} ${formatted.time}`;

    if (!usedLabels.has(uniqueKey)) {
      usedLabels.add(uniqueKey);

      xLabels.push({
        item,
        date: formatted.date,
        time: formatted.time,
        index,
      });
    }
  });

  return (
    <div className="chart-panel">

      <div className="chart-label">
        {label}
      </div>

      {/* THRESHOLD LEGEND */}
      <div className="chart-threshold-legend">

        <span className="legend-item">
          <span className="legend-line legend-actual" />
          Actual Readings
        </span>

        <span className="legend-item">
          <span className="legend-line legend-warning" />
          Warning
        </span>

        <span className="legend-item">
          <span className="legend-line legend-danger" />
          Danger
        </span>

      </div>

      <div className="chart-graph">

        <svg
          className="trend-chart"
          viewBox={`0 0 ${width} ${height}`}
          preserveAspectRatio="xMidYMid meet"
          role="img"
          aria-label={`${label} historical trend chart with warning and danger thresholds`}
        >

          {/* Y-AXIS GRID LINES AND LABELS */}
          {yTicks.map((tick, index) => (
            <g key={index}>

              <line
                x1={MARGIN.left}
                x2={width - MARGIN.right}
                y1={getY(tick)}
                y2={getY(tick)}
                stroke="#E2E8F0"
                strokeWidth="1"
              />

              <text
                x={MARGIN.left - 8}
                y={getY(tick)}
                textAnchor="end"
                dominantBaseline="middle"
                fontSize="11"
                fill="#64748B"
              >
                {formatValue(Number(tick.toFixed(2)))}
              </text>

            </g>
          ))}

          {/* WARNING AND DANGER THRESHOLD LINES */}
          {thresholdLines.map((line) => (
            <g key={line.key}>

              <line
                x1={MARGIN.left}
                x2={width - MARGIN.right}
                y1={getY(line.value)}
                y2={getY(line.value)}
                stroke={line.color}
                strokeWidth="2"
                strokeDasharray="7 4"
              />

              <text
                x={width - MARGIN.right - 4}
                y={getY(line.value) - 5}
                textAnchor="end"
                fontSize="9"
                fontWeight="700"
                fill={line.color}
                paintOrder="stroke"
                stroke="#FFFFFF"
                strokeWidth="3"
                strokeLinejoin="round"
              >
                {`${line.label}: ${formatValue(line.value)}`}
              </text>

            </g>
          ))}

          {/* X-AXIS LABELS: DATE ABOVE TIME */}
          {xLabels.map(({ item, date, time, index }) => (
            <g
              key={`${item.time.getTime()}-${index}`}
              transform={`translate(${getX(item.time)}, ${height - 35})`}
            >
              <text
                textAnchor="middle"
                fontSize="11"
                fill="#64748B"
              >
                <tspan x="0" dy="0">
                  {date}
                </tspan>

                <tspan x="0" dy="15">
                  {time}
                </tspan>
              </text>
            </g>
          ))}

          {/* Y-AXIS TITLE */}
          <text
            x="15"
            y={MARGIN.top + plotHeight / 2}
            textAnchor="middle"
            fontSize="12"
            fontWeight="600"
            fill="#475569"
            transform={`rotate(-90 15 ${MARGIN.top + plotHeight / 2})`}
          >
            {axisLabel}
          </text>

          {/* HISTORICAL TREND LINE */}
          {data.length > 1 && (
            <polyline
              points={points}
              fill="none"
              stroke="#28734D"
              strokeWidth="2.5"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          )}

          {/* INDIVIDUAL HISTORICAL READINGS */}
          {data.map((item, index) => (
            <circle
              key={`${parameter}-${item.time.getTime()}-${index}`}
              cx={getX(item.time)}
              cy={getY(item.value)}
              r="4"
              fill="#FFFFFF"
              stroke="#28734D"
              strokeWidth="2"
            >
              <title>
                {`${formatValue(item.value)} - ${formatTime(item.time).date} ${formatTime(item.time).time}`}
              </title>
            </circle>
          ))}

        </svg>

      </div>

    </div>
  );
}

export default HistoricalReadings;
