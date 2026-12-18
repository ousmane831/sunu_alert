import { Navigate } from "react-router-dom";
import { isAuthenticated } from "../utils/auth.js";

export default function ProtectedRoute({ children }) {
  return isAuthenticated() ? children : <Navigate to="/admin/login" replace />;
}
