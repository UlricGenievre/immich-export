.PHONY: run stop clean dist compile test

# Lancer l'environnement de développement sous Docker
run:
	@if [ ! -f config.json ]; then \
		echo "Erreur : Le fichier config.json est manquant à la racine du projet."; \
		echo "Veuillez copier config.json.example vers config.json à la racine et le configurer."; \
		exit 1; \
	fi
	docker compose -f .docker/docker-compose.yml up -d

# Arrêter l'environnement de développement
stop:
	docker compose -f .docker/docker-compose.yml down

# Vérifier la syntaxe du script python
compile:
	python3 -m py_compile immich-export.py

# Exécuter les tests unitaires
test: compile
	python3 -m unittest test_immich_export.py

# Préparer le dossier de distribution dist/ pour le NAS (dépend des tests)
dist: test
	@mkdir -p dist
	cp immich-export.py dist/
	@echo "=========================================================="
	@echo "Le dossier 'dist/' est prêt pour le déploiement !"
	@echo "Copiez le contenu du dossier 'dist/' sur votre NAS."
	@echo "Fichiers inclus :"
	@echo "  - dist/immich-export.py"
	@echo "  - dist/Dockerfile"
	@echo "  - dist/docker-compose.yml"
	@echo "  - dist/config.json.example"
	@echo "N'oubliez pas d'y créer un fichier config.json à partir de l'exemple."
	@echo "=========================================================="

# Nettoyer les ressources générées localement
clean:
	docker compose -f .docker/docker-compose.yml down -v --remove-orphans || true
	rm -f dist/immich-export.py
	rm -rf data/
	rm -rf logs/
