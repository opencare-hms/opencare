// SPDX-License-Identifier: AGPL-3.0-or-later
import { Navigate, Route, Routes, useLocation } from "react-router-dom";

import Layout from "./components/Layout.jsx";
import { Spinner } from "./components/ui.jsx";
import { useAuth } from "./lib/auth.jsx";
import AdminPage from "./pages/AdminPage.jsx";
import AdmissionPage from "./pages/AdmissionPage.jsx";
import AdtPage from "./pages/AdtPage.jsx";
import BillingPage from "./pages/BillingPage.jsx";
import BureaucracyPage from "./pages/BureaucracyPage.jsx";
import CollabPage from "./pages/CollabPage.jsx";
import DashboardPage from "./pages/DashboardPage.jsx";
import DocumentsPage from "./pages/DocumentsPage.jsx";
import ErAccessPage from "./pages/ErAccessPage.jsx";
import ErPage from "./pages/ErPage.jsx";
import IntensiveCarePage from "./pages/IntensiveCarePage.jsx";
import LabPage from "./pages/LabPage.jsx";
import LoginPage from "./pages/LoginPage.jsx";
import MaternalPage from "./pages/MaternalPage.jsx";
import OpdPage from "./pages/OpdPage.jsx";
import PatientQrPage from "./pages/PatientQrPage.jsx";
import PatientRecordPage from "./pages/PatientRecordPage.jsx";
import PatientsPage from "./pages/PatientsPage.jsx";
import PharmacyPage from "./pages/PharmacyPage.jsx";
import ProfilePage from "./pages/ProfilePage.jsx";
import RadiologyPage from "./pages/RadiologyPage.jsx";
import ReportsPage from "./pages/ReportsPage.jsx";
import ScreeningPage from "./pages/ScreeningPage.jsx";
import StatisticsPage from "./pages/StatisticsPage.jsx";
import StructuresPage from "./pages/StructuresPage.jsx";
import SurgeryPage from "./pages/SurgeryPage.jsx";
import WherePage from "./pages/WherePage.jsx";

function RequireAuth({ children }) {
  const { status } = useAuth();
  const location = useLocation();

  if (status === "loading") {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <Spinner className="h-8 w-8" />
      </div>
    );
  }

  if (status !== "authenticated") {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }

  return children;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        element={
          <RequireAuth>
            <Layout />
          </RequireAuth>
        }
      >
        <Route index element={<DashboardPage />} />
        <Route path="pazienti" element={<PatientsPage />} />
        <Route path="pazienti/:patientId" element={<PatientRecordPage />} />
        <Route path="pazienti/:patientId/qr" element={<PatientQrPage />} />
        <Route path="ricoveri" element={<AdtPage />} />
        <Route path="ricoveri/:admissionId" element={<AdmissionPage />} />
        <Route path="terapia-intensiva" element={<IntensiveCarePage />} />
        <Route path="comunicazioni" element={<CollabPage />} />
        <Route path="pronto-soccorso" element={<ErPage />} />
        <Route path="pronto-soccorso/:accessId" element={<ErAccessPage />} />
        <Route path="ambulatorio" element={<OpdPage />} />
        <Route path="laboratorio" element={<LabPage />} />
        <Route path="radiologia" element={<RadiologyPage />} />
        <Route path="farmacia" element={<PharmacyPage />} />
        <Route path="materno-infantile" element={<MaternalPage />} />
        <Route path="screening" element={<ScreeningPage />} />
        <Route path="sala-operatoria" element={<SurgeryPage />} />
        <Route path="referti" element={<ReportsPage />} />
        <Route path="documenti" element={<DocumentsPage />} />
        <Route path="burocrazia" element={<BureaucracyPage />} />
        <Route path="dove" element={<WherePage />} />
        <Route path="statistiche" element={<StatisticsPage />} />
        <Route path="strutture" element={<StructuresPage />} />
        <Route path="amministrazione" element={<AdminPage />} />
        <Route path="profilo" element={<ProfilePage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
