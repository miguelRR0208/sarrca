#!/bin/bash
# Corre una sola vez, cuando PostgreSQL crea la base con el volumen vacío.
# El usuario principal (POSTGRES_USER) es el dueño de las tablas y solo lo usan las migraciones
# y los comandos de instalación. La web y el worker entran con el usuario de la aplicación, que
# recibe sus permisos tabla por tabla con `manage.py aplicar_permisos`.
set -euo pipefail

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
    -v app="$SARRCA_DB_USUARIO" -v clave="$SARRCA_DB_CONTRASENA" -v base="$POSTGRES_DB" <<'SQL'
CREATE ROLE :"app" LOGIN PASSWORD :'clave';
ALTER DATABASE :"base" SET timezone TO 'America/Mexico_City';
SQL
