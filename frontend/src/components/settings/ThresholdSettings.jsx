
import { useEffect, useState } from "react";
import { getToken } from "../../services/auth";

const API_URL = `${(
  import.meta.env.VITE_API_BASE_URL || "http://localhost:5000"
).replace(/\/+$/, "")}/api`;

const DEFAULTS = {
  ph: {
    safe_min: 6.5,
    safe_max: 9.0,
    warning_min: 6.0,
    warning_max: 9.5,
  },
  temperature: {
    safe_min: 27,
    safe_max: 30,
    warning_min: 26,
    warning_max: 31,
  },
  turbidity: {
    safe_min: 0,
    safe_max: 50,
    warning_min: null,
    warning_max: 60,
  },
};

const parameterInfo = [
  { key: "ph", label: "pH Level", unit: "pH" },
  { key: "temperature", label: "Temperature", unit: "°C" },
  { key: "turbidity", label: "Turbidity", unit: "NTU" },
];

function ThresholdSettings({ isAdmin }) {
  const [thresholds, setThresholds] = useState(DEFAULTS);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    async function loadThresholds() {
      try {
        const response = await fetch(`${API_URL}/settings/thresholds`, {
          headers: {
            Authorization: `Bearer ${getToken()}`,
          },
        });

        const data = await response.json();

        if (!response.ok) {
          throw new Error(data.message || "Failed to load thresholds");
        }

        setThresholds((previous) => ({
          ...previous,
          ...data,
        }));
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    }

    loadThresholds();
  }, []);

  function handleChange(parameter, field, value) {
    if (!isAdmin) return;

    setThresholds((previous) => ({
      ...previous,
      [parameter]: {
        ...previous[parameter],
        [field]: value,
      },
    }));

    setMessage("");
    setError("");
  }

  async function saveThresholds(values) {
    if (!isAdmin) return;

    setSaving(true);
    setMessage("");
    setError("");

    try {
      const payload = {};

      for (const parameter of parameterInfo) {
        const range = values[parameter.key];

        const min = Number(range.safe_min);
        const max = Number(range.safe_max);

        if (
          range.safe_min === "" ||
          range.safe_max === "" ||
          !Number.isFinite(min) ||
          !Number.isFinite(max) ||
          min >= max
        ) {
          throw new Error(
            `Please enter a valid minimum and maximum for ${parameter.label}.`
          );
        }

        const warningMin =
          range.warning_min === "" || range.warning_min == null
            ? null
            : Number(range.warning_min);

        const warningMax =
          range.warning_max === "" || range.warning_max == null
            ? null
            : Number(range.warning_max);

        if (
          (warningMin !== null && !Number.isFinite(warningMin)) ||
          (warningMax !== null && !Number.isFinite(warningMax)) ||
          (warningMin !== null && warningMin > min) ||
          (warningMax !== null && warningMax < max)
        ) {
          throw new Error(
            `Warning limits for ${parameter.label} must include the safe range.`
          );
        }

        payload[parameter.key] = {
          safe_min: min,
          safe_max: max,
          warning_min: warningMin,
          warning_max: warningMax,
        };
      }

      const response = await fetch(`${API_URL}/settings/thresholds`, {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${getToken()}`,
        },
        body: JSON.stringify(payload),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.message || "Unable to save settings");
      }

      setMessage("Threshold settings saved successfully!");
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  function restoreDefaults() {
    if (!isAdmin) return;

    const confirmed = window.confirm(
      "Restore the default SWaMS threshold values?"
    );

    if (confirmed) {
      setThresholds(DEFAULTS);
      saveThresholds(DEFAULTS);
    }
  }

  if (loading) {
    return (
      <section className="settings-card">
        <p className="settings-description">Loading settings...</p>
      </section>
    );
  }

  return (
    <section className="settings-card">
      <div className="settings-card-header">
        <h2 className="settings-card-title">
          Alert Threshold Management
        </h2>

        <p className="settings-card-description">
          {isAdmin
            ? "Set the acceptable minimum and maximum values for each water-quality parameter."
            : "View the acceptable minimum and maximum values for each water-quality parameter."}
        </p>

        {!isAdmin && (
          <p className="settings-help">
            You have view-only access to these settings.
            Contact an administrator to make changes.
          </p>
        )}
      </div>

      <div className="settings-form">
        {parameterInfo.map((parameter) => (
          <div
            className="settings-parameter"
            key={parameter.key}
          >
            <h3 className="settings-label">
              {parameter.label}
            </h3>

            <div className="settings-range-grid">
              {[
                ["safe_min", "Safe Minimum"],
                ["safe_max", "Safe Maximum"],
                ["warning_min", "Warning Minimum"],
                ["warning_max", "Warning Maximum"],
              ].map(([field, label]) => (
                <label className="settings-field" key={field}>
                  <span className="settings-label">
                    {label} ({parameter.unit})
                  </span>

                  <input
                    className="settings-input"
                    type="number"
                    step="any"
                    value={
                      thresholds[parameter.key]?.[field] ?? ""
                    }
                    disabled={!isAdmin}
                    onChange={(e) =>
                      handleChange(
                        parameter.key,
                        field,
                        e.target.value
                      )
                    }
                  />
                </label>
              ))}
            </div>
          </div>
        ))}
      </div>

      {isAdmin && message && (
        <p className="settings-message settings-message-success">
          ✓ {message}
        </p>
      )}

      {error && (
        <p className="settings-message settings-message-error">
          {error}
        </p>
      )}

      {isAdmin && (
        <div className="settings-actions">
          <button
            className="settings-button settings-button-primary"
            onClick={() => saveThresholds(thresholds)}
            disabled={saving}
          >
            {saving ? "Saving..." : "Save Changes"}
          </button>

          <button
            className="settings-button settings-button-secondary"
            onClick={restoreDefaults}
            disabled={saving}
          >
            Restore Defaults
          </button>
        </div>
      )}
    </section>
  );
}

export default ThresholdSettings;
