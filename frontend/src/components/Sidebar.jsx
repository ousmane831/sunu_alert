import { useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { ExternalLink, LayoutDashboard, LogOut, Megaphone, Menu, X } from "lucide-react";
import Logo from "./Logo.jsx";
import { clearTokens, getUsername } from "../utils/auth.js";

export default function Sidebar() {
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const logout = () => {
    clearTokens();
    navigate("/admin/login");
  };
  return (
    <aside className={`sunu-sidebar ${open ? "open" : ""}`}>
      <div className="sidebar-top">
        <Link to="/admin/dashboard" className="text-decoration-none" onClick={() => setOpen(false)}><Logo light /></Link>
        <button className="btn btn-link text-white p-1 sidebar-toggle" onClick={() => setOpen(!open)} aria-label="Menu">
          {open ? <X /> : <Menu />}
        </button>
      </div>
      <div className="sidebar-panel">
        <nav className="d-flex flex-column gap-1">
          <NavLink to="/admin/dashboard" onClick={() => setOpen(false)}><LayoutDashboard size={18} /> Tableau de bord</NavLink>
          <Link to="/signaler" target="_blank"><Megaphone size={18} /> Formulaire citoyen <ExternalLink size={12} /></Link>
        </nav>
        <div className="sidebar-footer">
          <div className="small opacity-75 mb-2">Connecté : <strong>{getUsername() || "administrateur"}</strong></div>
          <button className="btn btn-outline-light btn-sm w-100" onClick={logout}><LogOut size={16} className="me-1" /> Déconnexion</button>
        </div>
      </div>
    </aside>
  );
}
