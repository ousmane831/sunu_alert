import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import Navbar from "./components/Navbar.jsx";
import Footer from "./components/Footer.jsx";
import ProtectedRoute from "./components/ProtectedRoute.jsx";
import Home from "./pages/Home.jsx";
import ReportForm from "./pages/ReportForm.jsx";
import ReportResult from "./pages/ReportResult.jsx";
import TrackReport from "./pages/TrackReport.jsx";
import AdminLogin from "./pages/AdminLogin.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import ReportDetail from "./pages/ReportDetail.jsx";

export default function App() {
  const { pathname } = useLocation();
  const isAdminArea = pathname.startsWith("/admin") && pathname !== "/admin/login";
  return (
    <div className="app-shell">
      {!isAdminArea && <Navbar />}
      <main className="flex-grow-1">
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/signaler" element={<ReportForm />} />
          <Route path="/signalement/resultat" element={<ReportResult />} />
          <Route path="/suivi" element={<TrackReport />} />
          <Route path="/admin/login" element={<AdminLogin />} />
          <Route path="/admin" element={<Navigate to="/admin/dashboard" replace />} />
          <Route path="/admin/dashboard" element={<ProtectedRoute><Dashboard /></ProtectedRoute>} />
          <Route path="/admin/reports/:id" element={<ProtectedRoute><ReportDetail /></ProtectedRoute>} />
          <Route path="*" element={<NotFound />} />
        </Routes>
      </main>
      {!isAdminArea && <Footer />}
    </div>
  );
}

function NotFound() {
  return (
    <div className="container py-5 text-center">
      <h1 className="display-6 fw-bold">Page introuvable</h1>
      <p className="text-muted">La page demandée n'existe pas.</p>
      <a className="btn btn-sunu" href="/">Retour à l'accueil</a>
    </div>
  );
}
