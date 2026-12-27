#!/bin/bash
# Uso: ./nuevo-post.sh nombre-del-archivo (sin .md)
pandoc "/home/brian/Documents/MiPaginaREAL/blog/src/$1.md" -o "/home/brian/Documents/MiPaginaREAL/blog/$1.html" --template=/templates/post.html --from markdown --to html5
echo "Generado con exito! Dona a ElSeñorB :)"
