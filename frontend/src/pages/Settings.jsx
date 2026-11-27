
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { getToken, getCurrentUser } from "../services/auth";
import "../styles/Settings.css";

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

function Settings() {
  const navigate = useNavigate();

  const currentUser = getCurrentUser();
  const isAdmin = currentUser?.role === "admin";

  // Threshold states
  const [thresholds, setThresholds] = useState(DEFAULTS);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  // SMS states - admin and operator
  const [mobileNumber, setMobileNumber] = useState("");
  const [mobilePassword, setMobilePassword] = useState("");
  const [savingMobile, setSavingMobile] = useState(false);
  const [mobileMessage, setMobileMessage] = useState("");
  const [mobileError, setMobileError] = useState("");

  // Change Username states
  const [newUsername, setNewUsername] = useState(
    currentUser?.username || ""
  );
  const [usernamePassword, setUsernamePassword] = useState("");
  const [savingUsername, setSavingUsername] = useState(false);
  const [usernameMessage, setUsernameMessage] = useState("");
  const [usernameError, setUsernameError] = useState("");

  // Change Password states
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [savingPassword, setSavingPassword] = useState(false);
  const [passwordMessage, setPasswordMessage] = useState("");
  const [passwordError, setPasswordError] = useState("");

  // Load thresholds for admin and operator
  useEffect(() => {
    async function loadThresholds() {
      try {
        const response = await fetch(
          `${API_URL}/settings/thresholds`,
          {
            headers: {
              Authorization: `Bearer ${getToken()}`,
            },
          }
        );

        const data = await response.json();

        if (!response.ok) {
          throw new Error(
            data.message || "Failed to load thresholds"
          );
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

  // Load operator mobile number for both admin and operator
  useEffect(() => {
    async function loadOperatorMobile() {
      try {
        const response = await fetch(
          `${API_URL}/settings/operator-mobile`,
          {
            headers: {
              Authorization: `Bearer ${getToken()}`,
            },
          }
        );

        const data = await response.json();

        if (!response.ok) {
          throw new Error(
            data.message || "Failed to load operator mobile number"
          );
        }

        setMobileNumber(data.mobile_number || "");
      } catch (err) {
        setMobileError(err.message);
      }
    }

    loadOperatorMobile();
  }, []);

  // Save operator mobile number - admin and operator
  async function saveOperatorMobile() {
    setSavingMobile(true);
    setMobileMessage("");
    setMobileError("");

    try {
      const number = mobileNumber.trim();

      if (!mobilePassword) {
        throw new Error(
          "Enter your current password to change the mobile number."
        );
      }

      if (!/^\+639\d{9}$/.test(number)) {
        throw new Error(
          "Enter a valid Philippine mobile number in the format +639XXXXXXXXX."
        );
      }

      const response = await fetch(
        `${API_URL}/settings/operator-mobile`,
        {
          method: "PUT",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${getToken()}`,
          },
          body: JSON.stringify({
            mobile_number: number,
            current_password: mobilePassword,
          }),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data.message || "Unable to save operator mobile number"
        );
      }

      setMobileNumber(data.mobile_number || number);
      setMobilePassword("");
      setMobileMessage(
        data.message || "Operator mobile number updated successfully."
      );
    } catch (err) {
      setMobileError(err.message);
    } finally {
      setSavingMobile(false);
    }
  }


  async function changeUsername() {
    setUsernameMessage("");
    setUsernameError("");

    const username = newUsername.trim();

    if (!username || !usernamePassword) {
      setUsernameError(
        "Enter a new username and your current password."
      );
      return;
    }

    if (!/^[A-Za-z0-9_.-]{3,30}$/.test(username)) {
      setUsernameError(
        "Username must be 3-30 characters and may contain only letters, numbers, dots, underscores, and hyphens."
      );
      return;
    }

    setSavingUsername(true);

    try {
      const response = await fetch(
        `${API_URL}/auth/change-username`,
        {
          method: "PUT",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${getToken()}`,
          },
          body: JSON.stringify({
            new_username: username,
            current_password: usernamePassword,
          }),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data.message || "Unable to change username."
        );
      }

      setNewUsername(data.username || username);
      setUsernamePassword("");
      setUsernameMessage(
        data.message || "Username changed successfully."
      );

    } catch (err) {
      setUsernameError(err.message);
    } finally {
      setSavingUsername(false);
    }
  }

  // Change the current user's password
  async function changePassword() {
    setPasswordMessage("");
    setPasswordError("");

    if (!currentPassword || !newPassword || !confirmPassword) {
      setPasswordError("Please complete all password fields.");
      return;
    }

    if (newPassword.length < 8) {
      setPasswordError(
        "New password must contain at least 8 characters."
      );
      return;
    }

    if (newPassword !== confirmPassword) {
      setPasswordError("New passwords do not match.");
      return;
    }

    if (currentPassword === newPassword) {
      setPasswordError(
        "Your new password must be different from your current password."
      );
      return;
    }

    setSavingPassword(true);

    try {
      const response = await fetch(
        `${API_URL}/auth/change-password`,
        {
          method: "PUT",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${getToken()}`,
          },
          body: JSON.stringify({
            current_password: currentPassword,
            new_password: newPassword,
          }),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data.message || "Unable to change password."
        );
      }

      setPasswordMessage(
        data.message || "Password changed successfully."
      );

      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
    } catch (err) {
      setPasswordError(err.message);
    } finally {
      setSavingPassword(false);
    }
  }

  // Update threshold input - admin only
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

  // Save threshold settings - admin only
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

      const response = await fetch(
        `${API_URL}/settings/thresholds`,
        {
          method: "PUT",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${getToken()}`,
          },
          body: JSON.stringify(payload),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data.message || "Unable to save settings"
        );
      }

      setMessage("Threshold settings saved successfully!");
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  // Restore default thresholds - admin only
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
      <main className="settings-main">
        <p className="settings-description">
          Loading settings...
        </p>
      </main>
    );
  }

  return (
    <main className="settings-main">

      {/* PAGE HEADER */}
      <header className="settings-header">
        <div>
          <button
            className="settings-button settings-button-secondary"
            onClick={() => navigate("/")}
          >
            ← Back to Dashboard
          </button>
        </div>

        <h1 className="settings-title">
          System Settings
        </h1>

        <p className="settings-description">
          Configure your SWaMS water-quality monitoring system.
        </p>
      </header>

      {/* TWO-COLUMN LAYOUT */}
      <div className="settings-grid">

        {/* LEFT COLUMN: THRESHOLD MANAGEMENT */}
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

                  <label className="settings-field">
                    <span className="settings-label">
                      Safe Minimum ({parameter.unit})
                    </span>

                    <input
                      className="settings-input"
                      type="number"
                      step="any"
                      value={thresholds[parameter.key]?.safe_min ?? ""}
                      disabled={!isAdmin}
                      onChange={(e) =>
                        handleChange(
                          parameter.key,
                          "safe_min",
                          e.target.value
                        )
                      }
                    />
                  </label>

                  <label className="settings-field">
                    <span className="settings-label">
                      Safe Maximum ({parameter.unit})
                    </span>

                    <input
                      className="settings-input"
                      type="number"
                      step="any"
                      value={thresholds[parameter.key]?.safe_max ?? ""}
                      disabled={!isAdmin}
                      onChange={(e) =>
                        handleChange(
                          parameter.key,
                          "safe_max",
                          e.target.value
                        )
                      }
                    />
                  </label>

                  <label className="settings-field">
                    <span className="settings-label">
                      Warning Minimum ({parameter.unit})
                    </span>

                    <input
                      className="settings-input"
                      type="number"
                      step="any"
                      value={thresholds[parameter.key]?.warning_min ?? ""}
                      disabled={!isAdmin}
                      onChange={(e) =>
                        handleChange(
                          parameter.key,
                          "warning_min",
                          e.target.value
                        )
                      }
                    />
                  </label>

                  <label className="settings-field">
                    <span className="settings-label">
                      Warning Maximum ({parameter.unit})
                    </span>

                    <input
                      className="settings-input"
                      type="number"
                      step="any"
                      value={thresholds[parameter.key]?.warning_max ?? ""}
                      disabled={!isAdmin}
                      onChange={(e) =>
                        handleChange(
                          parameter.key,
                          "warning_max",
                          e.target.value
                        )
                      }
                    />
                  </label>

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

        {/* RIGHT COLUMN: SMS AND PASSWORD SETTINGS */}
        <div className="settings-side-column">

          {/* SMS SETTINGS - ADMIN AND OPERATOR */}
          <section className="settings-card">

            <div className="settings-card-header">
              <h2 className="settings-card-title">
                SMS Notification Settings
              </h2>

              <p className="settings-card-description">
                Configure the operator's mobile number that will
                receive water-quality alert notifications.
              </p>
            </div>

            <div className="settings-form">
              <label className="settings-field">
                <span className="settings-label">
                  Operator Mobile Number
                </span>

                <input
                  className="settings-input"
                  type="tel"
                  placeholder="+639XXXXXXXXX"
                  value={mobileNumber}
                  onChange={(e) => {
                    setMobileNumber(e.target.value);
                    setMobileMessage("");
                    setMobileError("");
                  }}
                />

                <span className="settings-help">
                  Use Philippine international format, for example:
                  +639XXXXXXXXX.
                </span>
              </label>

              <label className="settings-field">
                <span className="settings-label">
                  Current Password
                </span>

                <input
                  className="settings-input"
                  type="password"
                  placeholder="Enter current password"
                  autoComplete="current-password"
                  value={mobilePassword}
                  onChange={(e) => {
                    setMobilePassword(e.target.value);
                    setMobileMessage("");
                    setMobileError("");
                  }}
                />
              </label>
            </div>

            {mobileMessage && (
              <p className="settings-message settings-message-success">
                ✓ {mobileMessage}
              </p>
            )}

            {mobileError && (
              <p className="settings-message settings-message-error">
                {mobileError}
              </p>
            )}

            <div className="settings-actions">
              <button
                className="settings-button settings-button-primary"
                onClick={saveOperatorMobile}
                disabled={savingMobile}
              >
                {savingMobile ? "Saving..." : "Save Mobile Number"}
              </button>
            </div>

          </section>

          {/* CHANGE USERNAME */}
          <section className="settings-card">

            <div className="settings-card-header">
              <h2 className="settings-card-title">
                Change Username
              </h2>

              <p className="settings-card-description">
                Update the username used to sign in to your SWaMS account.
              </p>
            </div>

            <div className="settings-form">

              <label className="settings-field">
                <span className="settings-label">
                  New Username
                </span>

                <input
                  className="settings-input"
                  type="text"
                  placeholder="Enter new username"
                  autoComplete="username"
                  value={newUsername}
                  onChange={(e) => {
                    setNewUsername(e.target.value);
                    setUsernameMessage("");
                    setUsernameError("");
                  }}
                />

                <span className="settings-help">
                  Use 3-30 characters: letters, numbers, dots,
                  underscores, or hyphens.
                </span>
              </label>

              <label className="settings-field">
                <span className="settings-label">
                  Current Password
                </span>

                <input
                  className="settings-input"
                  type="password"
                  placeholder="Enter current password"
                  autoComplete="current-password"
                  value={usernamePassword}
                  onChange={(e) => {
                    setUsernamePassword(e.target.value);
                    setUsernameMessage("");
                    setUsernameError("");
                  }}
                />
              </label>

            </div>

            {usernameMessage && (
              <p className="settings-message settings-message-success">
                ✓ {usernameMessage}
              </p>
            )}

            {usernameError && (
              <p className="settings-message settings-message-error">
                {usernameError}
              </p>
            )}

            <div className="settings-actions">
              <button
                type="button"
                className="settings-button settings-button-primary"
                onClick={changeUsername}
                disabled={savingUsername}
              >
                {savingUsername ? "Updating..." : "Update Username"}
              </button>
            </div>

          </section>

          {/* CHANGE PASSWORD - ADMIN AND OPERATOR */}
          <section className="settings-card">

            <div className="settings-card-header">
              <h2 className="settings-card-title">
                Change Password
              </h2>

              <p className="settings-card-description">
                Update your account password to keep your SWaMS account secure.
              </p>
            </div>

            <div className="settings-form">

              <label className="settings-field">
                <span className="settings-label">
                  Current Password
                </span>

                <input
                  className="settings-input"
                  type="password"
                  placeholder="Enter current password"
                  autoComplete="current-password"
                  value={currentPassword}
                  onChange={(e) => {
                    setCurrentPassword(e.target.value);
                    setPasswordMessage("");
                    setPasswordError("");
                  }}
                />
              </label>

              <label className="settings-field">
                <span className="settings-label">
                  New Password
                </span>

                <input
                  className="settings-input"
                  type="password"
                  placeholder="Enter new password"
                  autoComplete="new-password"
                  value={newPassword}
                  onChange={(e) => {
                    setNewPassword(e.target.value);
                    setPasswordMessage("");
                    setPasswordError("");
                  }}
                />

                <span className="settings-help">
                  Password must contain at least 8 characters.
                </span>
              </label>

              <label className="settings-field">
                <span className="settings-label">
                  Confirm New Password
                </span>

                <input
                  className="settings-input"
                  type="password"
                  placeholder="Confirm new password"
                  autoComplete="new-password"
                  value={confirmPassword}
                  onChange={(e) => {
                    setConfirmPassword(e.target.value);
                    setPasswordMessage("");
                    setPasswordError("");
                  }}
                />
              </label>

            </div>

            {passwordMessage && (
              <p className="settings-message settings-message-success">
                ✓ {passwordMessage}
              </p>
            )}

            {passwordError && (
              <p className="settings-message settings-message-error">
                {passwordError}
              </p>
            )}

            <div className="settings-actions">
              <button
                type="button"
                className="settings-button settings-button-primary"
                onClick={changePassword}
                disabled={savingPassword}
              >
                {savingPassword ? "Updating..." : "Update Password"}
              </button>
            </div>

          </section>

        </div>
      </div>
    </main>
  );
}

export default Settings;
