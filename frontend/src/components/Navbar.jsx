import { useState } from "react";
import { Link, NavLink } from "react-router-dom";
import { Megaphone, Menu, X } from "lucide-react";
import Logo from "./Logo.jsx";

export default function Navbar() {
  const [open, setOpen] = useState(false);
  const close = () => setOpen(false);
  return (
    <header className="sunu-navbar">
      <nav className="container d-flex align-items-center justify-content-between py-3">
        <Link to="/" onClick={close} className="text-decoration-none"><Logo /></Link>
        <button className="btn btn-link d-lg-none text-dark p-1" onClick={() => setOpen(!open)} aria-label="Menu">
          {open ? <X /> : <Menu />}
        </button>
        <div className={`sunu-nav-links ${open ? "open" : ""}`}>
          <NavLink to="/" end onClick={close}>Accueil</NavLink>
          <a href="/#fonctionnement" onClick={close}>Comment ça marche</a>
          <NavLink to="/suivi" onClick={close}>Suivre un signalement</NavLink>
          <NavLink to="/admin/login" onClick={close}>Espace administrateur</NavLink>
          <Link to="/signaler" onClick={close} className="btn btn-sunu-red btn-sm ms-lg-2">
            <Megaphone size={16} className="me-1" /> Signaler un problème
          </Link>
        </div>
      </nav>
    </header>
  );
}
