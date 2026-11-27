
import { useNavigate } from "react-router-dom";
import { getCurrentUser } from "../services/auth";

import ThresholdSettings from "../components/settings/ThresholdSettings";
import OperatorMobileSettings from "../components/settings/OperatorMobileSettings";
import ChangeUsername from "../components/settings/ChangeUsername";
import ChangePassword from "../components/settings/ChangePassword";

import "../styles/Settings.css";

function Settings() {
  const navigate = useNavigate();

  const currentUser = getCurrentUser();
  const isAdmin = currentUser?.role === "admin";

  return (
    <main className="settings-main">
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

      <div className="settings-grid">
        <ThresholdSettings isAdmin={isAdmin} />

        <div className="settings-side-column">
          <OperatorMobileSettings />
          <ChangeUsername />
          <ChangePassword />
        </div>
      </div>
    </main>
  );
}

export default Settings;
