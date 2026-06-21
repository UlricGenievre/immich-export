FROM python:3.11-alpine

# Empêcher Python d'écrire des fichiers .pyc sur le disque
ENV PYTHONDONTWRITEBYTECODE=1

# Forcer l'affichage immédiat des logs
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Copier le script python dans l'image
COPY immich-export.py .

# Commande de lancement (cherche config.json par défaut dans le dossier courant)
CMD ["python", "immich-export.py", "config.json"]
