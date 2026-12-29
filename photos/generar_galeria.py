#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Genera el index.html de una galería a partir de plantilla-galeria/index.html.

Uso habitual desde la carpeta que contiene los originales y/o la carpeta webp/:
    python generar_galeria.py --title "Viaje 2026" \
        --output "/ruta/al/repositorio/photos/viaje-2026" --update-index

Por defecto busca los .webp directamente en --input (o en ./webp si existe),
los copia a <output>/images/ y genera <output>/index.html.
"""

from __future__ import annotations

import argparse
import filecmp
import html
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path
from urllib.parse import quote

IMAGE_EXTENSIONS = {".webp"}
MAIN_GALLERY_PATTERN = re.compile(
    r'(<main\s+class=["\']photo-grid["\']\s*>)(.*?)(</main>)',
    flags=re.IGNORECASE | re.DOTALL,
)
MAIN_INDEX_PATTERN = re.compile(
    r'(<main\s+class=["\']gallery-grid["\']\s*>)(.*?)(</main>)',
    flags=re.IGNORECASE | re.DOTALL,
)


def natural_sort_key(path: Path):
    """Orden natural: foto2.webp aparece antes que foto10.webp."""
    return [int(part) if part.isdigit() else part.casefold()
            for part in re.split(r"(\d+)", path.name)]


def nice_title(folder_name: str) -> str:
    words = re.sub(r"[-_]+", " ", folder_name).strip()
    return words.title() if words else "Nueva galería"


def pretty_alt(filename: str) -> str:
    stem = Path(filename).stem
    return re.sub(r"\s+", " ", re.sub(r"[_-]+", " ", stem)).strip() or "Fotografía"


def find_template(custom_template: str | None) -> Path:
    if custom_template:
        candidate = Path(custom_template).expanduser().resolve()
        if candidate.is_file():
            return candidate
        raise FileNotFoundError(f"No encuentro la plantilla indicada: {candidate}")

    script_dir = Path(__file__).resolve().parent
    cwd = Path.cwd().resolve()
    candidates = [
        script_dir / "plantilla-galeria" / "index.html",
        script_dir / "photos" / "plantilla-galeria" / "index.html",
        cwd / "plantilla-galeria" / "index.html",
        cwd / "photos" / "plantilla-galeria" / "index.html",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()

    searched = "\n  - ".join(str(p) for p in candidates)
    raise FileNotFoundError(
        "No he encontrado plantilla-galeria/index.html. Guarda este script en "
        "la carpeta photos/ del repositorio o usa --template.\n" 
        f"Rutas comprobadas:\n  - {searched}"
    )


def choose_source(input_arg: str | None) -> Path:
    source = Path(input_arg).expanduser().resolve() if input_arg else Path.cwd().resolve()
    if not source.is_dir():
        raise NotADirectoryError(f"La carpeta de entrada no existe: {source}")

    # El conversor anterior guarda las imágenes finales en una subcarpeta webp/.
    if source.name.casefold() != "webp":
        webp_subfolder = source / "webp"
        if webp_subfolder.is_dir() and any(
            f.is_file() and f.suffix.casefold() in IMAGE_EXTENSIONS
            for f in webp_subfolder.iterdir()
        ):
            return webp_subfolder.resolve()
    return source


def collect_images(source: Path) -> list[Path]:
    files = [
        f for f in source.iterdir()
        if f.is_file() and not f.name.startswith(".")
        and f.suffix.casefold() in IMAGE_EXTENSIONS
    ]
    files.sort(key=natural_sort_key)
    if not files:
        other_images = [
            f.name for f in source.iterdir()
            if f.is_file() and f.suffix.casefold() in {
                ".jpg", ".jpeg", ".png", ".tif", ".tiff", ".heic", ".avif", ".bmp"
            }
        ]
        extra = (
            "\nHe encontrado imágenes en otros formatos (por ejemplo: "
            + ", ".join(other_images[:5])
            + "). Primero conviértelas a WebP con convertir_a_webp.py."
            if other_images else ""
        )
        raise FileNotFoundError(
            f"No he encontrado archivos .webp en: {source}{extra}"
        )

    # Evita dos nombres que solo se diferencien por mayúsculas, algo conflictivo
    # al publicar desde Windows/macOS en algunos servidores.
    seen: dict[str, str] = {}
    for file in files:
        key = file.name.casefold()
        if key in seen:
            raise ValueError(
                "Hay dos archivos con nombres que solo se diferencian por "
                f"mayúsculas/minúsculas: {seen[key]} y {file.name}"
            )
        seen[key] = file.name
    return files


def url_filename(filename: str) -> str:
    return quote(filename, safe="-._~")


def make_photo_links(files: list[Path]) -> str:
    blocks = []
    for index, file in enumerate(files, start=1):
        filename_url = url_filename(file.name)
        alt = html.escape(pretty_alt(file.name), quote=True)
        label = html.escape(pretty_alt(file.name), quote=True)
        blocks.append(
            f'    <a href="images/{filename_url}" target="_blank" '
            f'rel="noopener noreferrer" '
            f'aria-label="Abrir {label} en una pestaña nueva">\n'
            f'      <img src="images/{filename_url}" alt="{alt}" '
            f'width="600" height="200" loading="lazy" decoding="async">\n'
            f'    </a>'
        )
    return "\n".join(blocks)


def relative_url(target: Path, base_dir: Path) -> str:
    """URL relativa entre carpetas, codificando nombres con espacios/acentos."""
    relative = os.path.relpath(target, base_dir)
    return "/".join(quote(part, safe="-._~") for part in Path(relative).parts)


def adapt_template_paths(template_html: str, template_path: Path, output_dir: Path) -> str:
    """Ajusta los enlaces relativos al sitio si output no es photos/<galería>."""
    photos_root = template_path.parent.parent
    site_root = photos_root.parent
    try:
        output_dir.relative_to(site_root)
    except ValueError:
        raise ValueError(
            "La carpeta de destino debe estar dentro de la raíz del sitio web "
            f"({site_root}) para que funcionen las rutas CSS y de navegación."
        )

    replacements = {
        "../../css/style.css": relative_url(site_root / "css" / "style.css", output_dir),
        "../photos.css": relative_url(photos_root / "photos.css", output_dir),
        "../../favicon.ico": relative_url(site_root / "favicon.ico", output_dir),
        "../../index.html": relative_url(site_root / "index.html", output_dir),
        "../../blog/index.html": relative_url(site_root / "blog" / "index.html", output_dir),
    }
    result = template_html
    for old, new in replacements.items():
        result = result.replace(old, new)
    return result


def write_text_atomically(destination: Path, content: str, overwrite: bool) -> None:
    if destination.exists() and not overwrite:
        raise FileExistsError(
            f"Ya existe {destination}. No lo he sobrescrito. Usa --overwrite "
            "si quieres reemplazarlo."
        )
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", newline="\n", delete=False,
        dir=str(destination.parent), suffix=".tmp"
    ) as temp_file:
        temp_file.write(content)
        temp_name = temp_file.name
    Path(temp_name).replace(destination)


def copy_images(files: list[Path], images_dir: Path, overwrite: bool) -> tuple[int, int]:
    images_dir.mkdir(parents=True, exist_ok=True)
    copied = 0
    unchanged = 0

    # Comprobar primero todos los posibles conflictos para no dejar una copia a medias.
    for source in files:
        target = images_dir / source.name
        if target.exists() and source.resolve() != target.resolve():
            if filecmp.cmp(source, target, shallow=False):
                continue
            if not overwrite:
                raise FileExistsError(
                    f"Ya existe una imagen diferente con el nombre {target}. "
                    "Renombra uno de los archivos o utiliza --overwrite."
                )

    for source in files:
        target = images_dir / source.name
        if source.resolve() == target.resolve():
            unchanged += 1
        elif target.exists() and filecmp.cmp(source, target, shallow=False):
            unchanged += 1
        else:
            shutil.copy2(source, target)
            copied += 1
    return copied, unchanged


def update_photos_index(
    index_path: Path,
    photos_root: Path,
    output_dir: Path,
    title: str,
    overwrite: bool,
) -> bool:
    if not index_path.is_file():
        raise FileNotFoundError(f"No encuentro el índice principal: {index_path}")

    try:
        gallery_relative = output_dir.relative_to(photos_root)
    except ValueError:
        raise ValueError(
            "Para usar --update-index, la galería debe estar dentro de la carpeta photos/."
        )

    gallery_url = "/".join(quote(part, safe="-._~") for part in gallery_relative.parts)
    link_url = f'{gallery_url}/index.html'
    preview_url = f'{gallery_url}/preview.webp'

    content = index_path.read_text(encoding="utf-8")
    if re.search(r'href=["\']' + re.escape(link_url) + r'["\']', content):
        print(f"[INFO] El índice principal ya contiene la galería {link_url}; no añado otra tarjeta.")
        return False

    match = MAIN_INDEX_PATTERN.search(content)
    if not match:
        raise ValueError(
            f"No encuentro <main class=\"gallery-grid\"> en {index_path}; "
            "no he modificado el índice principal."
        )

    safe_title = html.escape(title, quote=True)
    card = f'''\n
    <article class="gallery-card">
      <a class="gallery-card__link" href="{link_url}" aria-label="Abrir la galería {safe_title}">
        <img
          class="gallery-card__image"
          src="{preview_url}"
          alt="Collage de cuatro fotografías de {safe_title}"
          width="600"
          height="200"
          loading="lazy"
          decoding="async"
        >
      </a>
      <h2 class="gallery-card__title">{safe_title}</h2>
    </article>\n'''

    updated = content[:match.end(2)] + card + content[match.end(2):]
    write_text_atomically(index_path, updated, overwrite=True)
    return True


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Genera automáticamente photos/<galería>/index.html usando la "
            "plantilla existente y añade las imágenes WebP a images/."
        ),
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--input", "-i", default=None,
        help="Carpeta con los WebP. Si contiene una subcarpeta webp/ con imágenes, se usa esa automáticamente."
    )
    parser.add_argument(
        "--output", "-o", default=".",
        help="Carpeta de la galería dentro del repositorio (se crearán index.html e images/)."
    )
    parser.add_argument(
        "--title", "-t", default=None,
        help="Título visible de la galería. Por defecto se deduce del nombre de la carpeta de destino."
    )
    parser.add_argument(
        "--template", default=None,
        help="Ruta a plantilla-galeria/index.html. Por defecto se busca junto al script."
    )
    parser.add_argument(
        "--overwrite", action="store_true",
        help="Permite sobrescribir index.html o imágenes existentes con el mismo nombre."
    )
    parser.add_argument(
        "--update-index", action="store_true",
        help="Añade también una tarjeta en photos/index.html (la miniatura preview.webp la haces tú en GIMP)."
    )
    parser.add_argument(
        "--photos-index", default=None,
        help="Ruta alternativa al index.html principal de /photos/; solo se usa con --update-index."
    )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    try:
        template_path = find_template(args.template)
        template_html = template_path.read_text(encoding="utf-8")
        if "NOMBRE DE LA GALERÍA" not in template_html:
            raise ValueError(
                "La plantilla no contiene el marcador 'NOMBRE DE LA GALERÍA'. "
                "Asegúrate de usar la plantilla de photos/plantilla-galeria/."
            )
        if not MAIN_GALLERY_PATTERN.search(template_html):
            raise ValueError(
                "La plantilla no contiene <main class=\"photo-grid\">...</main>; "
                "no puedo insertar las fotografías."
            )

        source_dir = choose_source(args.input)
        files = collect_images(source_dir)
        output_dir = Path(args.output).expanduser().resolve()
        title = args.title.strip() if args.title and args.title.strip() else nice_title(output_dir.name)

        if output_dir.exists() and not output_dir.is_dir():
            raise NotADirectoryError(f"La ruta de destino no es una carpeta: {output_dir}")

        photos_root = template_path.parent.parent
        site_root = photos_root.parent
        try:
            output_dir.relative_to(site_root)
        except ValueError:
            raise ValueError(
                "El destino debe estar dentro del repositorio del sitio. "
                f"La raíz detectada a partir de la plantilla es: {site_root}\n"
                "Ejemplo: --output \"/ruta/repositorio/photos/viaje-2026\""
            )

        print(f"[INFO] Plantilla: {template_path}")
        print(f"[INFO] Fotos:     {source_dir}")
        print(f"[INFO] Destino:   {output_dir}")
        print(f"[INFO] Título:    {title}")
        print(f"[INFO] Imágenes WebP encontradas: {len(files)}")

        html_path = output_dir / "index.html"
        if html_path.exists() and not args.overwrite:
            raise FileExistsError(
                f"Ya existe {html_path}. No lo he sobrescrito. Usa --overwrite "
                "si quieres regenerar la galería."
            )

        copied, unchanged = copy_images(files, output_dir / "images", args.overwrite)

        safe_title = html.escape(title, quote=True)
        generated = re.sub(
            r"<!--\s*Sustituye NOMBRE DE LA GALERÍA por el nombre que quieras\.\s*-->",
            f"<!-- Galería: {safe_title}. Generada con generar_galeria.py. -->",
            template_html,
        )
        generated = generated.replace("NOMBRE DE LA GALERÍA", safe_title)
        generated = re.sub(
            r"<!--\s*PLANTILLA DE GALERÍA.*?-->",
            "<!-- Galería generada automáticamente. Las imágenes se encuentran en images/ y se abren en una pestaña nueva. -->",
            generated,
            flags=re.IGNORECASE | re.DOTALL,
        )
        generated = adapt_template_paths(generated, template_path, output_dir)
        photo_match = MAIN_GALLERY_PATTERN.search(generated)
        assert photo_match is not None
        links = "\n" + make_photo_links(files) + "\n  "
        generated = (
            generated[:photo_match.start(2)]
            + links
            + generated[photo_match.end(2):]
        )

        write_text_atomically(html_path, generated, overwrite=args.overwrite)

        index_updated = False
        if args.update_index:
            main_index = (
                Path(args.photos_index).expanduser().resolve()
                if args.photos_index else photos_root / "index.html"
            )
            index_updated = update_photos_index(
                main_index, photos_root, output_dir, title, args.overwrite
            )

        print("\n[OK] Galería generada correctamente.")
        print(f"     HTML:              {html_path}")
        print(f"     Imágenes copiadas: {copied}")
        print(f"     Ya estaban iguales: {unchanged}")
        print(f"     Fotos en el HTML:  {len(files)}")
        if args.update_index:
            print(f"     Índice /photos/:   {'tarjeta añadida' if index_updated else 'sin cambios'}")
            print(f"     Miniatura:         {output_dir / 'preview.webp'} (créala en GIMP)")
        print("\nRecuerda revisar los textos alt y crear preview.webp para la portada de /photos/.")
        return 0

    except (OSError, ValueError) as error:
        print(f"\n[ERROR] {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
