#!/usr/bin/env python3
"""Convierte imágenes de la carpeta actual a WebP 4:3 usando FFmpeg.

- Salida inicial: 1440x1080 (horizontal) o 1080x1440 (vertical).
- Tamaño máximo estricto: 200.000 bytes por imagen.
- Crea ./webp/ y deja allí los archivos convertidos.
- No modifica ni mueve los originales.
- Si hace falta para cumplir el límite, reduce primero la calidad y después
  la resolución, manteniendo siempre la proporción 4:3.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

MAX_BYTES_DEFAULT = 200_000  # 180 KB decimales
START_UNIT = 360             # 4*360 x 3*360 = 1440x1080
MIN_UNIT = 80                # mínimo de reserva: 320x240
QUALITY_MAX = 82
QUALITY_MIN = 18

# Formatos habituales. Los RAW de cámara dependen de los decodificadores
# incluidos en la compilación local de FFmpeg.
SUPPORTED_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".gif",
    ".heic", ".heif", ".avif", ".jxl",
    ".dng", ".cr2", ".cr3", ".nef", ".nrw", ".arw", ".orf",
    ".rw2", ".raf", ".srw", ".pef",
}


def run_command(command: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, capture_output=True, text=True)


def check_program(program: str) -> None:
    if shutil.which(program) is None:
        print(f"ERROR: no encuentro '{program}'. Instala FFmpeg y asegúrate de que está en el PATH.", file=sys.stderr)
        raise SystemExit(1)


def get_orientation(path: Path) -> bool:
    """Devuelve True si la imagen debe tratarse como vertical.

    Considera también la rotación EXIF que FFmpeg aplicará automáticamente.
    """
    command = [
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height:stream_tags=rotate:stream_side_data=rotation",
        "-of", "json", str(path),
    ]
    result = run_command(command)
    if result.returncode != 0:
        detail = (result.stderr or "No se pudo leer la imagen.").strip().splitlines()
        raise RuntimeError(detail[-1] if detail else "No se pudo leer la imagen.")

    try:
        data = json.loads(result.stdout)
        stream = data["streams"][0]
        width = int(stream["width"])
        height = int(stream["height"])
        rotation = 0.0

        for side_data in stream.get("side_data_list", []):
            if "rotation" in side_data:
                rotation = float(side_data["rotation"])
                break
        else:
            rotation = float(stream.get("tags", {}).get("rotate", 0) or 0)

        if int(round(rotation)) % 180 != 0:
            width, height = height, width

        return height > width
    except (KeyError, IndexError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise RuntimeError("FFprobe no ha podido determinar las dimensiones/orientación.") from exc


def dimensions(unit: int, portrait: bool) -> tuple[int, int]:
    """Genera dimensiones exactas 4:3, en orientación horizontal o vertical."""
    if portrait:
        return 3 * unit, 4 * unit
    return 4 * unit, 3 * unit


def encode_webp(
    source: Path,
    destination: Path,
    width: int,
    height: int,
    quality: int,
) -> None:
    # Ajusta la imagen para llenar el lienzo 4:3 y recorta centrado el sobrante.
    # FFmpeg aplica automáticamente la rotación indicada por EXIF.
    video_filter = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={width}:{height}"
    )
    command = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(source),
        "-map", "0:v:0", "-frames:v", "1",
        "-vf", video_filter,
        "-an", "-sn", "-dn",
        "-map_metadata", "-1",
        "-c:v", "libwebp",
        "-preset", "photo",
        "-compression_level", "6",
        "-quality", str(quality),
        "-pix_fmt", "yuv420p",
        str(destination),
    ]
    result = run_command(command)
    if result.returncode != 0:
        detail = (result.stderr or "Error desconocido de FFmpeg.").strip().splitlines()
        raise RuntimeError(detail[-1] if detail else "FFmpeg no pudo convertir el archivo.")
    if not destination.exists():
        raise RuntimeError("FFmpeg terminó sin generar el archivo de salida.")


def encode_under_limit(
    source: Path,
    temp_path: Path,
    width: int,
    height: int,
    max_bytes: int,
) -> int | None:
    """Busca la mayor calidad (0-82) que cumple el límite en estas dimensiones."""
    encode_webp(source, temp_path, width, height, QUALITY_MAX)
    if temp_path.stat().st_size <= max_bytes:
        return QUALITY_MAX

    encode_webp(source, temp_path, width, height, QUALITY_MIN)
    if temp_path.stat().st_size > max_bytes:
        return None

    # Búsqueda binaria: maximiza la calidad que cabe en el límite.
    low = QUALITY_MIN
    high = QUALITY_MAX - 1
    best_quality = QUALITY_MIN

    while low <= high:
        middle = (low + high) // 2
        encode_webp(source, temp_path, width, height, middle)
        if temp_path.stat().st_size <= max_bytes:
            best_quality = middle
            low = middle + 1
        else:
            high = middle - 1

    # Deja en el temporal exactamente la versión elegida.
    encode_webp(source, temp_path, width, height, best_quality)
    if temp_path.stat().st_size > max_bytes:
        # Protección ante pequeñas variaciones del codificador.
        return None
    return best_quality


def convert_one(source: Path, output_dir: Path, max_bytes: int, overwrite: bool) -> tuple[str, str]:
    destination = output_dir / f"{source.stem}.webp"
    temp_path = output_dir / f".{source.stem}.processing.webp"

    if destination.exists() and not overwrite:
        return "omitida", f"{source.name}: ya existe {destination.name} (usa --overwrite para sustituirla)."

    try:
        portrait = get_orientation(source)
        unit = START_UNIT
        chosen_quality: int | None = None
        chosen_dimensions: tuple[int, int] | None = None

        while unit >= MIN_UNIT:
            width, height = dimensions(unit, portrait)
            chosen_quality = encode_under_limit(
                source, temp_path, width, height, max_bytes
            )
            if chosen_quality is not None:
                chosen_dimensions = (width, height)
                break
            if unit == MIN_UNIT:
                break
            unit = max(MIN_UNIT, int(unit * 0.90))

        # Último recurso: calidad inferior a 18 en la resolución mínima.
        if chosen_quality is None:
            width, height = dimensions(MIN_UNIT, portrait)
            for quality in (14, 10, 5, 0):
                encode_webp(source, temp_path, width, height, quality)
                if temp_path.stat().st_size <= max_bytes:
                    chosen_quality = quality
                    chosen_dimensions = (width, height)
                    break

        if chosen_quality is None or chosen_dimensions is None:
            raise RuntimeError(
                f"no se ha podido cumplir el límite de {max_bytes:,} bytes ni a 320x240."
            )

        final_size = temp_path.stat().st_size
        if final_size > max_bytes:
            raise RuntimeError("la comprobación final ha superado el límite de tamaño.")

        temp_path.replace(destination)
        width, height = chosen_dimensions
        size_kb = final_size / 1000
        note = ""
        if (width, height) != dimensions(START_UNIT, portrait):
            note = " [resolución reducida para respetar el límite]"
        return "correcta", (
            f"{source.name} -> {destination.name} | {width}x{height} | "
            f"calidad {chosen_quality} | {size_kb:.1f} KB{note}"
        )
    finally:
        if temp_path.exists():
            temp_path.unlink()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Convierte las imágenes de una carpeta a WebP 4:3 de máximo 200 KB."
    )
    parser.add_argument(
        "--input", type=Path, default=Path.cwd(),
        help="Carpeta con las imágenes originales (por defecto: carpeta actual).",
    )
    parser.add_argument(
        "--max-kb", type=int, default=200,
        help="Tamaño máximo en KB decimales por imagen (por defecto: 200).",
    )
    parser.add_argument(
        "--overwrite", action="store_true",
        help="Sustituye archivos .webp que ya existan en la carpeta de salida.",
    )
    args = parser.parse_args()

    input_dir = args.input.expanduser().resolve()
    if not input_dir.is_dir():
        print(f"ERROR: la carpeta no existe: {input_dir}", file=sys.stderr)
        return 1
    if args.max_kb < 1:
        print("ERROR: --max-kb debe ser mayor que cero.", file=sys.stderr)
        return 1

    check_program("ffmpeg")
    check_program("ffprobe")

    output_dir = input_dir / "webp"
    output_dir.mkdir(exist_ok=True)
    max_bytes = args.max_kb * 1000

    # Solo se revisa el contenido directo de la carpeta; nunca webp/.
    sources = sorted(
        path for path in input_dir.iterdir()
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
    )

    if not sources:
        print(f"No he encontrado imágenes compatibles en: {input_dir}")
        print(f"La carpeta de salida está preparada: {output_dir}")
        return 0

    print(f"Origen: {input_dir}")
    print(f"Destino: {output_dir}")
    print(f"Límite: {args.max_kb} KB ({max_bytes:,} bytes) por imagen\n")

    counts = {"correcta": 0, "omitida": 0, "error": 0}
    for source in sources:
        try:
            status, message = convert_one(source, output_dir, max_bytes, args.overwrite)
            counts[status] += 1
            print(f"[{status.upper()}] {message}")
        except Exception as exc:  # continúa con las demás imágenes
            counts["error"] += 1
            print(f"[ERROR] {source.name}: {exc}")

    print("\nResumen:")
    print(f"  Convertidas: {counts['correcta']}")
    print(f"  Omitidas:    {counts['omitida']}")
    print(f"  Errores:     {counts['error']}")
    print("\nLos originales no se han modificado ni movido.")
    return 1 if counts["error"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
