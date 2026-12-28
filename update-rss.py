#!/usr/bin/env python3
"""
Genera rss.xml y blog/index.html a partir de los archivos Markdown de blog/src/
Uso: python3 update-rss.py
"""

import re
from datetime import datetime
from pathlib import Path

# === Configuración ===
SRC_DIR = Path("blog/src")
RSS_OUTPUT = Path("rss.xml")
INDEX_OUTPUT = Path("blog/index.html")
BASE_URL = "https://elsenorb.github.io/blog/"
SITE_TITLE = "Blog/Artículos/Notas de ElSeñorB"
SITE_LINK = "https://elsenorb.github.io/blog/index.html"
SITE_DESC = "Blog personal de ElSeñorB"
# =====================

MESES = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4,
    "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
    "septiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
    # por si acaso con mayúscula
    "Enero": 1, "Febrero": 2, "Marzo": 3, "Abril": 4,
    "Mayo": 5, "Junio": 6, "Julio": 7, "Agosto": 8,
    "Septiembre": 9, "Octubre": 10, "Noviembre": 11, "Diciembre": 12,
}

def parse_frontmatter(content: str) -> dict:
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", content, re.DOTALL)
    if not match:
        return {}
    fm_text, body = match.groups()
    data = {"body": body.strip()}
    for line in fm_text.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            data[key.strip()] = value.strip().strip('"').strip("'")
    return data

def parse_date(date_str: str) -> datetime:
    """Parsea fechas en formato español: '3 de diciembre de 2026' o '3 de diciembre, 2026'"""
    if not date_str:
        return datetime(1970, 1, 1)

    # Limpiar
    date_str = date_str.strip().lower()

    # Quitar posibles comas
    date_str = date_str.replace(",", "")

    # Expresión regular para "día de mes de año"
    match = re.search(r"(\d{1,2})\s+de\s+(\w+)\s+de\s+(\d{4})", date_str)
    if match:
        dia = int(match.group(1))
        mes_nombre = match.group(2)
        anio = int(match.group(3))

        mes = MESES.get(mes_nombre)
        if mes:
            try:
                return datetime(anio, mes, dia)
            except ValueError:
                pass

    # Si no funciona, intentar formatos numéricos por si acaso
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            continue

    print(f"  [Aviso] No pude entender la fecha: '{date_str}' → se usa 1970")
    return datetime(1970, 1, 1)

def rfc822_date(dt: datetime) -> str:
    return dt.strftime("%a, %d %b %Y %H:%M:%S +0100")

def main():
    posts = []

    if not SRC_DIR.exists():
        print(f"No existe la carpeta {SRC_DIR}")
        return

    for md_file in SRC_DIR.glob("*.md"):
        content = md_file.read_text(encoding="utf-8")
        data = parse_frontmatter(content)

        if not data.get("title"):
            print(f"Aviso: {md_file.name} no tiene title → se salta")
            continue

        html_name = md_file.stem + ".html"
        date_str = data.get("date", "")
        dt = parse_date(date_str)
        pub_date = rfc822_date(dt)

        description = data.get("description", "")
        if not description:
            body = re.sub(r"\s+", " ", data.get("body", ""))
            description = body[:140].strip() + "..."

        display_date = dt.strftime("%d/%m/%Y") if dt.year > 1970 else "??/??/????"

        posts.append({
            "title": data["title"],
            "link": BASE_URL + html_name,
            "guid": BASE_URL + html_name,
            "pubDate": pub_date,
            "description": description,
            "sort_date": dt,
            "filename": html_name,
            "display_date": display_date,
        })

    # Ordenar del más reciente al más antiguo
    posts.sort(key=lambda p: p["sort_date"], reverse=True)

    # ---------- Generar RSS ----------
    xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
<channel>
  <title>{SITE_TITLE}</title>
  <link>{SITE_LINK}</link>
  <description>{SITE_DESC}</description>
  <atom:link href="https://elsenorb.github.io/rss.xml" rel="self" type="application/rss+xml"/>
'''

    for p in posts:
        xml += f'''
  <item>
    <title>{p["title"]}</title>
    <link>{p["link"]}</link>
    <guid>{p["guid"]}</guid>
    <pubDate>{p["pubDate"]}</pubDate>
    <description>{p["description"]}</description>
  </item>
'''

    xml += '''
</channel>
</rss>
'''
    RSS_OUTPUT.write_text(xml, encoding="utf-8")
    print(f"✓ rss.xml generado con {len(posts)} posts")

    # ---------- Generar blog/index.html ----------
    index_html = '''<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Blog | ElSeñorB</title>
  <link rel="stylesheet" href="../css/style.css">
</head>
<body>
  <nav><h3>
    <a href="../index.html">Inicio</a> |
    <a href="../photos/index.html">Fotos</a>
  </h3></nav>
<div class="contenedor-imagenes2">
<img src="../images/blogindex-nakamura.webp" class="img-fija2" alt="paralelismo">
<img src="../images/outro.webp" class="img-fija2" alt="el futuro">
 </div>
  <h1 style="margin: 0;">Blog o artículos o notas</h1>
  <p>Aqui podrás encontrar todo lo que he escrito para esta pagina.</p>
  <ul>
'''

    for p in posts:
        index_html += f'    <li><a href="{p["filename"]}">({p["display_date"]}) {p["title"]}</a></li>\n'

    index_html += '''  </ul>
</body>
</html>
'''

    INDEX_OUTPUT.write_text(index_html, encoding="utf-8")
    print(f"✓ blog/index.html actualizado")

    print("\nPosts ordenados (más reciente primero):")
    for p in posts:
        print(f"  {p['display_date']} → {p['title']}")

if __name__ == "__main__":
    main()
