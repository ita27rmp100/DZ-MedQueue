import { Route, Routes } from 'react-router-dom';
import { ROLES } from '../utils/constants.js';
import { AppShell } from '../components/layout/AppShell.jsx';
import { ProtectedRoute } from './ProtectedRoute.jsx';
import { LoginPage } from '../pages/auth/LoginPage.jsx';
import { RegisterPage } from '../pages/auth/RegisterPage.jsx';
import { NotFoundPage, RoleHomeRedirect } from '../pages/NotFoundPage.jsx';
import { PatientDashboardPage } from '../pages/patient/PatientDashboardPage.jsx';
import { TakeTicketPage } from '../pages/patient/TakeTicketPage.jsx';
import { MyTicketPage } from '../pages/patient/MyTicketPage.jsx';
import { SecretaryDashboardPage } from '../pages/secretary/SecretaryDashboardPage.jsx';
import { ConsultationDaysPage } from '../pages/secretary/ConsultationDaysPage.jsx';
import { QueueManagementPage } from '../pages/secretary/QueueManagementPage.jsx';
import { DoctorDashboardPage } from '../pages/doctor/DoctorDashboardPage.jsx';
import { DoctorConsultationsPage } from '../pages/doctor/DoctorConsultationsPage.jsx';

export function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />

      <Route
        element={
          <ProtectedRoute>
            <AppShell />
          </ProtectedRoute>
        }
      >
        <Route path="/" element={<RoleHomeRedirect />} />

        <Route
          path="/patient"
          element={
            <ProtectedRoute allowedRoles={[ROLES.PATIENT]}>
              <PatientDashboardPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/patient/tickets/new"
          element={
            <ProtectedRoute allowedRoles={[ROLES.PATIENT]}>
              <TakeTicketPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/patient/ticket"
          element={
            <ProtectedRoute allowedRoles={[ROLES.PATIENT]}>
              <MyTicketPage />
            </ProtectedRoute>
          }
        />

        <Route
          path="/secretary"
          element={
            <ProtectedRoute allowedRoles={[ROLES.SECRETARY]}>
              <SecretaryDashboardPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/secretary/days"
          element={
            <ProtectedRoute allowedRoles={[ROLES.SECRETARY]}>
              <ConsultationDaysPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/secretary/queue"
          element={
            <ProtectedRoute allowedRoles={[ROLES.SECRETARY]}>
              <QueueManagementPage />
            </ProtectedRoute>
          }
        />

        <Route
          path="/doctor"
          element={
            <ProtectedRoute allowedRoles={[ROLES.DOCTOR]}>
              <DoctorDashboardPage />
            </ProtectedRoute>
          }
        />
        <Route
          path="/doctor/consultations"
          element={
            <ProtectedRoute allowedRoles={[ROLES.DOCTOR]}>
              <DoctorConsultationsPage />
            </ProtectedRoute>
          }
        />

        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}
