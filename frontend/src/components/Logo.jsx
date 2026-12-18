import mark from "../assets/logo-mark.png";
import full from "../assets/logo-full.png";

/** Logo officiel SUNU ALERT. variant="mark" : symbole + nom ; variant="full" : logo complet. */
export default function Logo({ light = false, variant = "mark", size }) {
  if (variant === "full") {
    return <img src={full} alt="SUNU ALERT" className="sunu-logo-full" style={size ? { width: size } : undefined} />;
  }
  return (
    <span className={`sunu-logo ${light ? "light" : ""}`}>
      <span className="sunu-logo-mark"><img src={mark} alt="" /></span>
      <span className="sunu-logo-text">SUNU <strong>ALERT</strong></span>
    </span>
  );
}
