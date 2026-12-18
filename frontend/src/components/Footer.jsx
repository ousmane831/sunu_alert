import { Link } from "react-router-dom";
import Logo from "./Logo.jsx";

export default function Footer() {
  return (
    <footer className="sunu-footer">
      <div className="container py-5">
        <div className="row g-4">
          <div className="col-lg-5">
            <div className="footer-logo"><Logo variant="full" /></div>
            <p className="mt-3 mb-1 opacity-75">« Un problème signalé, un quartier amélioré. »</p>
            <p className="small opacity-50 mb-0">
              Projet CivicTech réalisé dans le cadre d'un hackathon au Sénégal. SUNU ALERT est un outil de signalement
              et d'aide à la qualification : ce n'est pas une plateforme officielle de l'État et les dossiers ne sont
              pas transmis automatiquement à une administration.
            </p>
          </div>
          <div className="col-sm-6 col-lg-3">
            <h6 className="text-uppercase small fw-bold opacity-75">Citoyens</h6>
            <ul className="list-unstyled small">
              <li><Link to="/signaler">Signaler un problème</Link></li>
              <li><Link to="/suivi">Suivre mon signalement</Link></li>
            </ul>
          </div>
          <div className="col-sm-6 col-lg-4">
            <h6 className="text-uppercase small fw-bold opacity-75">Intelligence artificielle</h6>
            <ul className="list-unstyled small opacity-75">
              <li>Seamless M4T v2 (Meta)</li>
              <li>Muse Glimmer 30B (Meta Superintelligence Labs)</li>
              <li><Link to="/admin/login">Espace administrateur</Link></li>
            </ul>
          </div>
        </div>
        <div className="border-top border-light border-opacity-10 mt-4 pt-3 small opacity-50">
          © {new Date().getFullYear()} SUNU ALERT — MVP hackathon
        </div>
      </div>
    </footer>
  );
}
