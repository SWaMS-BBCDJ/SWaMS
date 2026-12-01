
/* =========================================================
   WATER QUALITY UTILITIES
   Calculates individual and overall sensor statuses.
   ========================================================= */

export function getParameterStatus(parameter, value, limits) {
  if (
    value == null ||
    value === "" ||
    !Number.isFinite(Number(value)) ||
    !limits
  ) {
    return "NOT EVALUATED";
  }

  const v = Number(value);
  const min = Number(limits.safe_min);
  const max = Number(limits.safe_max);

  if (
    !Number.isFinite(min) ||
    !Number.isFinite(max) ||
    min >= max
  ) {
    return "NOT EVALUATED";
  }

  // Validate physical sensor values.
  if (parameter === "ph" && (v < 0 || v > 14)) {
    return "NOT EVALUATED";
  }

  if (parameter === "temperature" && (v < -50 || v > 100)) {
    return "NOT EVALUATED";
  }

  if (parameter === "turbidity" && v < 0) {
    return "NOT EVALUATED";
  }

  // Safe: within configured safe range.
  if (v >= min && v <= max) {
    return "SAFE";
  }

  // Warning boundaries.
  const warningMin =
    limits.warning_min == null || limits.warning_min === ""
      ? null
      : Number(limits.warning_min);

  const warningMax =
    limits.warning_max == null || limits.warning_max === ""
      ? null
      : Number(limits.warning_max);

  // Warning: outside safe range but within warning boundaries.
  if (
    (v < min && (warningMin === null || v >= warningMin)) ||
    (v > max && (warningMax === null || v <= warningMax))
  ) {
    return "WARNING";
  }

  // Critical: beyond configured warning boundaries.
  return "DANGER";
}

export function getOverallStatus(statuses) {
  if (statuses.includes("DANGER")) {
    return "DANGER";
  }

  if (statuses.includes("WARNING")) {
    return "WARNING";
  }

  if (statuses.every((status) => status === "SAFE")) {
    return "SAFE";
  }

  return "NOT EVALUATED";
}
