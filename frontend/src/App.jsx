import { Navigate, Route, Routes } from "react-router-dom";

import AppShell from "./components/AppShell";
import BatchPage from "./pages/BatchPage";
import HealthPage from "./pages/HealthPage";
import MetricsPage from "./pages/MetricsPage";
import NotFoundPage from "./pages/NotFoundPage";
import RetrievalPage from "./pages/RetrievalPage";
import ValuatePage from "./pages/ValuatePage";

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Navigate to="/valuate" replace />} />
      <Route path="/" element={<AppShell />}>
        <Route index element={<Navigate to="/valuate" replace />} />
        <Route path="valuate" element={<ValuatePage />} />
        <Route path="retrieve" element={<RetrievalPage />} />
        <Route path="batch" element={<BatchPage />} />
        <Route path="health" element={<HealthPage />} />
        <Route path="metrics" element={<MetricsPage />} />
      </Route>
      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}
