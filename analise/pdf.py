"""Gera docs/DOCUMENTO.pdf a partir de docs/DOCUMENTO.md (imprime com o Microsoft Edge).

Uso:
    python analise/pdf.py
"""

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import markdown

DOCS = Path(__file__).resolve().parent.parent / "docs"
CSS = """
@page { size: A4; margin: 20mm 18mm; }
body { font: 10.5pt/1.45 'Segoe UI', Arial, sans-serif; color: #111; }
h1 { font-size: 18pt; line-height: 1.25; }
h2 { font-size: 13.5pt; margin-top: 18pt; border-bottom: 1px solid #ccc; }
h3 { font-size: 11.5pt; }
h2, h3 { break-after: avoid; }
table { border-collapse: collapse; width: 100%; font-size: 9pt; margin: 8pt 0; }
th, td { border: 1px solid #ccc; padding: 3pt 5pt; text-align: left; vertical-align: top; }
tr, img { break-inside: avoid; }
img { max-width: 100%; display: block; margin: 8pt auto; }
code { font-family: Consolas, monospace; font-size: 9pt; }
hr { border: 0; border-top: 1px solid #ccc; }
"""


def navegador() -> str:
    candidatos = [shutil.which("msedge"),
                  r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                  r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"]
    for c in candidatos:
        if c and Path(c).exists():
            return c
    raise SystemExit("Microsoft Edge nao encontrado.")


def main() -> int:
    corpo = markdown.markdown((DOCS / "DOCUMENTO.md").read_text(encoding="utf-8"),
                              extensions=["tables", "sane_lists"])
    # <base> faz os caminhos relativos das imagens valerem a partir de docs/.
    html = (f'<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">'
            f'<base href="{DOCS.as_uri()}/"><title>Lab05</title><style>{CSS}</style></head>'
            f"<body>{corpo}</body></html>")
    destino = DOCS / "DOCUMENTO.pdf"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        origem = Path(tmp) / "documento.html"
        origem.write_text(html, encoding="utf-8")
        subprocess.run([navegador(), "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                        "--allow-file-access-from-files", f"--user-data-dir={tmp}/perfil",
                        f"--print-to-pdf={destino}", origem.as_uri()], check=True, timeout=120)
    print(destino)
    return 0


if __name__ == "__main__":
    sys.exit(main())
