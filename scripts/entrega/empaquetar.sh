#!/usr/bin/env bash
# Genera el artefacto reproducible de USFQ Schedule a partir de un commit (por defecto HEAD).
# Solo empaqueta archivos versionados en Git: nunca .env, data/privado/, bases de datos ni el catálogo
# autorizado (que viven fuera de Git). Comprueba que no se colaron archivos sensibles.
#   bash scripts/entrega/empaquetar.sh [commit] [directorio_salida]
# La versión del nombre sale de USFQ_VERSION (por defecto v1.0); el workflow artefacto.yml usa el tag.
set -euo pipefail
commit="${1:-HEAD}"
salida="${2:-dist}"
version="${USFQ_VERSION:-v1.0}"
if [[ ! "$version" =~ ^v[0-9A-Za-z._-]+$ ]]; then
  echo "ERROR: USFQ_VERSION no válida: ${version}" >&2; exit 1
fi
sha="$(git rev-parse --short=12 "$commit")"
nombre="usfq-schedule-${version}-${sha}"
mkdir -p "$salida"
git archive --format=zip --prefix="${nombre}/" -o "${salida}/${nombre}.zip" "$commit"
# Comprobaciones: nada sensible dentro del artefacto.
if unzip -Z1 "${salida}/${nombre}.zip" | grep -E '(^|/)(\.env|.*\.pem|.*\.key|id_rsa|.*\.sqlite3?|.*\.dump)$|/data/privado/' \
    | grep -v '\.env\.example$'; then
  echo "ERROR: el artefacto contiene archivos sensibles" >&2; exit 1
fi
(cd "$salida" && sha256sum "${nombre}.zip" > "${nombre}.zip.sha256")
echo "Artefacto: ${salida}/${nombre}.zip ($(du -h "${salida}/${nombre}.zip" | cut -f1)), commit $(git rev-parse "$commit")"
cat "${salida}/${nombre}.zip.sha256"
