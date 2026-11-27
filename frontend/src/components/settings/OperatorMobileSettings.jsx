
import { useEffect, useState } from "react";
import { getToken } from "../../services/auth";

const API_URL = `${(
  import.meta.env.VITE_API_BASE_URL || "http://localhost:5000"
).replace(/\/+$/, "")}/api`;

function OperatorMobileSettings() {
  const [mobileNumber, setMobileNumber] = useState("");
  const [mobilePassword, setMobilePassword] = useState("");
  const [savingMobile, setSavingMobile] = useState(false);
  const [mobileMessage, setMobileMessage] = useState("");
  const [mobileError, setMobileError] = useState("");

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

  return (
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
  );
}

export default OperatorMobileSettings;
