#!/bin/bash
# Carga el .env sin ejecutarlo como código: admite valores con espacios, < > o comillas
# (por ejemplo KORA_MAIL_FROM=KORA <koramailhelp@gmail.com>). Uso: source scripts/_env.sh
if [ ! -f .env ]; then
    echo "Falta el archivo .env. Crea uno con: cp .env.example .env" >&2
    exit 1
fi
while IFS= read -r line || [ -n "$line" ]; do
    line="${line%$'\r'}"
    [[ -z "$line" || "$line" == \#* || "$line" != *=* ]] && continue
    key="${line%%=*}"
    value="${line#*=}"
    key="${key//[[:space:]]/}"
    [[ "$key" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] || continue
    # Quita comillas que rodean el valor
    if [[ "$value" =~ ^\"(.*)\"$ || "$value" =~ ^\'(.*)\'$ ]]; then
        value="${BASH_REMATCH[1]}"
    fi
    export "$key=$value"
done < .env
