
import { useState } from "react";
import { getToken } from "../../services/auth";

const API_URL = `${(
  import.meta.env.VITE_API_BASE_URL || "http://localhost:5000"
).replace(/\/+$/, "")}/api`;

function ChangeUsername() {
  const [newUsername, setNewUsername] = useState("");
  const [usernamePassword, setUsernamePassword] = useState("");
  const [savingUsername, setSavingUsername] = useState(false);
  const [usernameMessage, setUsernameMessage] = useState("");
  const [usernameError, setUsernameError] = useState("");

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

  return (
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
  );
}

export default ChangeUsername;
