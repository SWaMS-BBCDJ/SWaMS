
import { useState } from "react";
import { getToken } from "../../services/auth";

const API_URL = `${(
  import.meta.env.VITE_API_BASE_URL || "http://localhost:5000"
).replace(/\/+$/, "")}/api`;

function ChangePassword() {
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [savingPassword, setSavingPassword] = useState(false);
  const [passwordMessage, setPasswordMessage] = useState("");
  const [passwordError, setPasswordError] = useState("");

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

  return (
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
  );
}

export default ChangePassword;
