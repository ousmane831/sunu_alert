import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight, AudioLines, BrainCircuit, Camera, CheckCircle2, ClipboardList, Droplets, FileText,
  Lamp, LayoutDashboard, MapPin, Megaphone, Route, Search, Sparkles, Trash2, TriangleAlert,
} from "lucide-react";
import { getPublicStats } from "../api/reports.js";
import logoMark from "../assets/logo-mark.png";
import { CATEGORIES } from "../utils/labels.js";

const CAT_ICONS = { waste: Trash2, infrastructure: Route, flooding: Droplets, lighting: Lamp, other: TriangleAlert };
const CAT_TEXT = {
  waste: "Dépôts sauvages, canalisations bouchées, assainissement.",
  infrastructure: "Routes endommagées, nids de poule, ouvrages dégradés.",
  flooding: "Rues inondées, eaux stagnantes après la pluie.",
  lighting: "Lampadaires défectueux, quartiers plongés dans le noir.",
  other: "Tout autre problème affectant le cadre de vie.",
};

export default function Home() {
  const [stats, setStats] = useState(null);
  const [statsError, setStatsError] = useState(false);
  useEffect(() => { getPublicStats().then(setStats).catch(() => setStatsError(true)); }, []);

  return (
    <>
      <section className="hero">
        <div className="container position-relative">
          <div className="row align-items-center g-5">
            <div className="col-lg-6">
              <span className="hero-pill"><Sparkles size={14} /> CivicTech · Intelligence artificielle · Sénégal</span>
              <h1 className="hero-title">Un problème signalé,<br /><span>un quartier amélioré.</span></h1>
              <p className="hero-lead">
                Une photo, un message vocal ou quelques mots suffisent. SUNU ALERT analyse votre signalement avec
                l'intelligence artificielle et prépare une fiche claire, prête à être traitée.
              </p>
              <div className="d-flex flex-wrap gap-2">
                <Link to="/signaler" className="btn btn-sunu-red btn-lg"><Megaphone size={18} className="me-2" />Signaler un problème</Link>
                <Link to="/suivi" className="btn btn-outline-light btn-lg"><Search size={18} className="me-2" />Suivre mon signalement</Link>
              </div>
              <div className="hero-trust">
                <span><Camera size={15} /> Photo</span><span><AudioLines size={15} /> Voix</span><span><FileText size={15} /> Texte</span><span><MapPin size={15} /> Localisation</span>
              </div>
            </div>
            <div className="col-lg-6 d-none d-lg-block">
              <div className="hero-visual">
                <div className="hv-card hv-main">
                  <div className="d-flex justify-content-between align-items-center mb-2">
                    <span className="small fw-bold text-brand">EXEMPLE DE FICHE</span>
                    <span className="badge badge-soft-orange">Priorité haute</span>
                  </div>
                  <div className="fw-bold">Dépôt d'ordures devant une école</div>
                  <div className="small text-muted mb-3"><MapPin size={12} /> Pikine · Déchets et assainissement</div>
                  <div className="hv-steps">
                    {["Transcription du message vocal", "Analyse de la photo", "Cohérence voix / photo", "Recherche de doublons", "Fiche générée"].map((s) => (
                      <div key={s}><CheckCircle2 size={14} /> {s}</div>
                    ))}
                  </div>
                </div>
                <div className="hv-card hv-float hv-float-1"><AudioLines size={16} className="text-success" /> « Il y a beaucoup d'ordures devant notre école… »</div>
                <div className="hv-card hv-float hv-float-2"><BrainCircuit size={16} className="text-success" /> L'agent choisit ses outils</div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section className="container stats-strip">
        <div className="row g-3">
          <PublicStat label="Signalements reçus" value={stats?.total} />
          <PublicStat label="En cours de traitement" value={stats?.in_progress} />
          <PublicStat label="Problèmes résolus" value={stats?.resolved} />
          <PublicStat label="Catégories suivies" value={Object.keys(CATEGORIES).length} />
        </div>
        <p className="small text-muted text-center mt-2 mb-0">
          {statsError ? "Statistiques indisponibles : le serveur ne répond pas." : "Chiffres en temps réel issus de la base de données SUNU ALERT."}
        </p>
      </section>

      <section id="fonctionnement" className="container section">
        <div className="section-head">
          <span className="eyebrow">Comment ça marche ?</span>
          <h2>Du signalement à la fiche, en quatre étapes</h2>
        </div>
        <div className="row g-4">
          {[
            { icon: Camera, t: "1. Vous signalez", d: "Photo, message vocal ou texte : utilisez ce qui vous est le plus simple. La localisation se saisit librement." },
            { icon: BrainCircuit, t: "2. L'agent analyse", d: "L'agent IA décide lui-même des vérifications : transcription, analyse de la photo, cohérence, doublons." },
            { icon: ClipboardList, t: "3. La fiche est prête", d: "Catégorie, priorité proposée, description structurée et recommandation, avec le raisonnement de l'agent." },
            { icon: LayoutDashboard, t: "4. Un agent valide", d: "Les administrateurs vérifient, corrigent si besoin et suivent le traitement jusqu'à la résolution." },
          ].map(({ icon: Icon, t, d }) => (
            <div className="col-md-6 col-lg-3" key={t}>
              <div className="feature-card h-100"><span className="feature-icon"><Icon size={22} /></span><h3>{t}</h3><p>{d}</p></div>
            </div>
          ))}
        </div>
      </section>

      <section className="section-alt">
        <div className="container section">
          <div className="section-head">
            <span className="eyebrow">Deux modèles IA, un seul fournisseur : Meta</span>
            <h2>Une intelligence artificielle au service des quartiers</h2>
          </div>
          <div className="row g-4">
            <div className="col-md-6">
              <div className="model-card h-100">
                <div className="model-icon"><AudioLines size={26} /></div>
                <h3>Seamless M4T v2</h3>
                <p className="small text-muted mb-2">Meta · Parole → texte, traduction</p>
                <p>Écoute les messages vocaux des citoyens et les transforme en texte exploitable.</p>
                <div className="alert alert-light small mb-0 border">
                  Le français est pris en charge. Le <strong>wolof ne figure pas</strong> parmi les langues de Seamless M4T v2 :
                  un message en wolof est conservé et confié à un agent humain, jamais « transcrit » au hasard.
                </div>
              </div>
            </div>
            <div className="col-md-6">
              <div className="model-card h-100">
                <div className="model-icon"><BrainCircuit size={26} /></div>
                <h3>Muse Glimmer 30B</h3>
                <p className="small text-muted mb-2">Meta Superintelligence Labs · Raisonnement, vision, appel d'outils</p>
                <p>Le cerveau de l'agent : il comprend le problème, examine la photo, choisit les vérifications à faire et rédige la fiche.</p>
                <ul className="small mb-0 ps-3">
                  <li>N'invente ni lieu, ni date, ni intervention.</li>
                  <li>Ne décrit pas les personnes visibles sur les photos.</li>
                  <li>Ne rejette jamais un signalement : seul un humain décide.</li>
                </ul>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section className="container section">
        <div className="section-head">
          <span className="eyebrow">Catégories</span>
          <h2>Les problèmes que vous pouvez signaler</h2>
        </div>
        <div className="row g-3">
          {Object.entries(CATEGORIES).map(([key, label]) => {
            const Icon = CAT_ICONS[key];
            const n = stats?.by_category?.[key];
            return (
              <div className="col-sm-6 col-lg" key={key}>
                <div className="category-card h-100">
                  <span className={`cat-icon cat-${key}`}><Icon size={22} /></span>
                  <h3>{label}</h3>
                  <p>{CAT_TEXT[key]}</p>
                  {n != null && <span className="small fw-semibold text-brand">{n} signalement{n > 1 ? "s" : ""}</span>}
                </div>
              </div>
            );
          })}
        </div>
        <div className="cta-band mt-5">
          <img src={logoMark} alt="" className="cta-mark d-none d-md-block" />
          <div>
            <h2 className="h4 fw-bold mb-1">Vous avez constaté un problème dans votre quartier ?</h2>
            <p className="mb-0 opacity-75">Signalez-le en moins d'une minute.</p>
          </div>
          <Link to="/signaler" className="btn btn-sunu-red btn-lg fw-semibold">Signaler maintenant <ArrowRight size={18} className="ms-1" /></Link>
        </div>
      </section>
    </>
  );
}

function PublicStat({ label, value }) {
  return (
    <div className="col-6 col-lg-3">
      <div className="public-stat"><div className="value">{value ?? "—"}</div><div className="label">{label}</div></div>
    </div>
  );
}
