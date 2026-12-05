# LOL BURGUER — imagem para o servidor (VPS).
# No Windows do dia a dia nada muda: continua venv + pip (iniciar_servidor.bat).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    TZ=America/Sao_Paulo

WORKDIR /app

COPY requirements.txt .
# gunicorn = servidor de produção (só no contêiner; não entra no requirements do Windows)
RUN pip install -r requirements.txt gunicorn==23.0.0

COPY . .

# Arquivos estáticos (CSS, logo, ícones) prontos dentro da imagem, servidos pelo WhiteNoise
RUN python manage.py collectstatic --noinput \
    && chmod +x deploy/entrypoint.sh \
    && useradd --uid 1000 --create-home lolburguer \
    && mkdir -p /app/data \
    && chown -R lolburguer:lolburguer /app/data

USER lolburguer

EXPOSE 8000
ENTRYPOINT ["deploy/entrypoint.sh"]
