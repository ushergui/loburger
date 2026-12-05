#!/bin/sh
# Sobe o LOL BURGUER dentro do contêiner.
# Tudo que é dado (banco + fotos) fica em /app/data, que é a pasta data/ do servidor.
set -e

DB="${LOLBURGUER_DB_PATH:-/app/data/db.sqlite3}"
MEDIA="${LOLBURGUER_MEDIA_ROOT:-/app/data/media}"

mkdir -p "$MEDIA" /app/data/backups

# Fotos que vêm com o projeto (lanches, favicon): copia só as que ainda não existem,
# sem sobrescrever nada que a lanchonete tenha enviado pelo sistema.
cp -rn /app/media/. "$MEDIA"/ 2>/dev/null || true

# Cópia de segurança do banco antes de qualquer atualização de estrutura (migrate).
# Guarda as 10 mais recentes.
if [ -f "$DB" ]; then
    python - "$DB" <<'EOF'
import sqlite3, sys, datetime, pathlib
origem = sys.argv[1]
destino = pathlib.Path('/app/data/backups') / f"db-{datetime.datetime.now():%Y%m%d-%H%M%S}.sqlite3"
with sqlite3.connect(origem) as src, sqlite3.connect(destino) as dst:
    src.backup(dst)
antigos = sorted(pathlib.Path('/app/data/backups').glob('db-*.sqlite3'))[:-10]
for a in antigos:
    a.unlink()
print(f"Backup do banco: {destino}")
EOF
else
    echo "AVISO: banco não encontrado em $DB — será criado um banco VAZIO."
fi

python manage.py migrate --noinput
python manage.py gerar_contas_recorrentes || true

exec gunicorn lolburger.wsgi:application \
    --bind 0.0.0.0:8000 \
    --workers 2 \
    --timeout 60 \
    --access-logfile - \
    --error-logfile -
