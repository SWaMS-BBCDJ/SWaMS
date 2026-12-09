import { useState } from "react";

import useSensorReadings from "../hooks/useSensorReadings";
import useLatestReading from "../hooks/useLatestReading";
import useThresholds from "../hooks/useThresholds";
import useAlerts from "../hooks/useAlerts";
import useFilteredReadings from "../hooks/useFilteredReadings";
import useLatestLogs from "../hooks/useLatestLogs";
import useWaterQualityStatus from "../hooks/useWaterQualityStatus";
import useSortedAlerts from "../hooks/useSortedAlerts";
import useDateTimeFilters from "../hooks/useDateTimeFilters";

// Dashboard components
import Header from "../components/Header";
import DashboardMessages from "../components/DashboardMessages";
import StatusBanner from "../components/StatusBanner";
import LatestReading from "../components/LatestReading";
import LiveSensorReadings from "../components/LiveSensorReadings";
import HistoricalReadingsSection from "../components/HistoricalReadingsSection";
import MonitoringPanels from "../components/MonitoringPanels";
import DateFilter from "../components/DateFilter";

// Dashboard styles
import "../styles/Dashboard.css";
import "../styles/index.css";

function Dashboard() {
  const { readings, loading, error } = useSensorReadings();

  const {
    latestLiveReading,
    liveError,
    latestReadingStatus,
  } = useLatestReading();

  const {
    thresholds,
    thresholdError,
  } = useThresholds();

  const {
    startDate,
    endDate,
    startTime,
    endTime,
    setStartDate,
    setEndDate,
    setStartTime,
    setEndTime,
    clearDateFilter,
  } = useDateTimeFilters();

  const {
    incidentAlerts,
    alertError,
  } = useAlerts({
    startDate,
    endDate,
    startTime,
    endTime,
  });

  const [selectedParameter, setSelectedParameter] =
    useState("ph");

  const liveReading = latestLiveReading;

  const filteredReadings = useFilteredReadings({
    readings,
    startDate,
    endDate,
    startTime,
    endTime,
  });

  const latestLogs = useLatestLogs({
    filteredReadings,
    thresholds,
  });

  const {
    phStatus,
    temperatureStatus,
    turbidityStatus,
    overallStatus,
  } = useWaterQualityStatus({
    liveReading,
    thresholds,
  });

  const dangerParameters = [
    { name: "pH LEVEL", status: phStatus },
    { name: "TEMPERATURE", status: temperatureStatus },
    { name: "TURBIDITY", status: turbidityStatus },
  ]
    .filter(
      (parameter) =>
        String(parameter.status).toUpperCase() === "DANGER"
    )
    .map((parameter) => parameter.name);

  const currentAlerts = useSortedAlerts(incidentAlerts);

  return (
    <div className="app">
      <main className="dashboard-main">

        <Header />

        <DashboardMessages
          loading={loading}
          error={error}
          thresholdError={thresholdError}
          readings={readings}
        />

        <div className="status-summary-grid">
          <StatusBanner 
          status={overallStatus}
          dangerParameters={dangerParameters}
           />

          <LatestReading
            reading={liveReading}
            status={latestReadingStatus}
          />
        </div>

        <LiveSensorReadings
          liveReading={liveReading}
          liveError={liveError}
          phStatus={phStatus}
          temperatureStatus={temperatureStatus}
          turbidityStatus={turbidityStatus}
        />

        <DateFilter
          startDate={startDate}
          endDate={endDate}
          startTime={startTime}
          endTime={endTime}
          onStartDateChange={setStartDate}
          onEndDateChange={setEndDate}
          onStartTimeChange={setStartTime}
          onEndTimeChange={setEndTime}
          onClear={clearDateFilter}
        />

        <section className="dashboard-content-grid">

          <HistoricalReadingsSection
            readings={filteredReadings}
            thresholds={thresholds}
            selectedParameter={selectedParameter}
            onParameterChange={setSelectedParameter}
          />

          <MonitoringPanels
            latestLogs={latestLogs}
            currentAlerts={currentAlerts}
            alertError={alertError}
          />

        </section>
      </main>
    </div>
  );
}

export default Dashboard;