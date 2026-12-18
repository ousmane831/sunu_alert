"""
Préparation de l'audio pour Seamless M4T v2 : conversion en WAV mono 16 kHz.
La plateforme n'accepte que WAV ou MP3 ; les enregistrements du navigateur sont en WebM/M4A.
La conversion utilise ffmpeg (outil de traitement du signal, pas de l'IA), fourni par
le paquet pip `imageio-ffmpeg` (fonctionne sous Windows sans installation séparée).
"""
import shutil
import subprocess
import tempfile
from pathlib import Path

from .platform import AIServiceError

MAX_SECONDS = 120


def ffmpeg_path():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return shutil.which("ffmpeg")


def to_wav_16k(django_file) -> bytes:
    """Retourne le contenu WAV (PCM 16 bits, mono, 16 kHz) du fichier audio."""
    django_file.open("rb")
    django_file.seek(0)
    raw = django_file.read()
    django_file.seek(0)
    exe = ffmpeg_path()
    name = (django_file.name or "").lower()
    if not exe:
        if name.endswith(".wav"):
            return raw  # envoyé tel quel
        raise AIServiceError("Conversion audio impossible : ffmpeg est absent (pip install imageio-ffmpeg).")
    suffix = Path(name).suffix or ".bin"
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / f"in{suffix}"
        dst = Path(tmp) / "out.wav"
        src.write_bytes(raw)
        cmd = [exe, "-hide_banner", "-loglevel", "error", "-y", "-i", str(src), "-t", str(MAX_SECONDS),
               "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(dst)]
        try:
            subprocess.run(cmd, check=True, timeout=60, capture_output=True)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            raise AIServiceError("Le fichier audio n'a pas pu être décodé.")
        return dst.read_bytes()
