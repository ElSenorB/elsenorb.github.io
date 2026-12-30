---
title: "LEEME de mi pagina web"
---

Este es el repositorio de mi pagina web, es muy sencilla y donde he visto conveniente he dejado
alguna nota, aunque de por si es bastante intuitivo, si nunca has hecho una pagina estas como yo,
asi que sientete libre de usar la mia como plantilla.

![Pagina principal](images/README-preview.webp)

## La actualización del blog está ya automatizada:
1.    Generas el HTML con *pandoc* -> usando /templates/nuevo-post.sh y ahi
```bash
python3 nuevo-post.sh "nombre-blog" #(sin el .md al final)
```
2.    Actualizas blog/index.html y rss.xml con 
```bash
python3 update-rss.py
```
## La actualización de Fotos también está automatizada:
1.  en photos/ con **convertir_a_webp.py** pasas los archivos a WebP, reduces el tamaño y los ajustas a 4:3.
```bash
 -h, --help       #para ver la info

  --input    #Carpeta con las imágenes originales (por defecto: carpeta actual).

  --max-kb  #Tamaño máximo en KB decimales por imagen (por defecto: 200).

  --overwrite      #Sustituye archivos .webp que ya existan en la carpeta de salida.
```

2.  luego con **generar_galeria.py** crearas un HTML para las fotos que has convertido y añadiras este último al photos/index.html
```bash
python3 "RUTA/AL/REPOSITORIO/photos/generar_galeria.py" \
  --input "RUTA/A/TUS/FOTOS" \
  --output "RUTA/AL/REPOSITORIO/photos/viaje-2026" \
  --title "Viaje 2026" \
  --update-index
```

 !! Para la miniatura en photos/index.html, crea una y guárdala como `preview.webp` dentro de la carpeta de la galería (al mismo nivel que `index.html`, no dentro de `images/`). Usa también **600 × 200 px**.
