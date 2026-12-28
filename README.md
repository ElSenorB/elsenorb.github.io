---
title: "LEEME de mi pagina web"
---

Este es el repositorio de mi pagina web, es muy sencilla y donde he visto conveniente he dejado
alguna nota, aunque de por si es bastante intuitivo, si nunca has hecho una pagina estas como yo,
asi que sientete libre de usar la mia como plantilla.

![Pagina principal](images/README-preview.webp)

## La actualización del blog está ya automatizada:
1.    Generas el HTML con *pandoc* -> usando /templates/nuevo-post.sh y ahi
        **nuevo-post.sh nombre-blog** (sin el .md al final)
2.    Actualizas blog/index.html y rss.xml con **update-rss.py**
