SHELL := /usr/bin/env bash

.PHONY: flutter-pub-get flutter-run flutter-analyze backend-run backend-worker enrichment-worker setup-ubuntu clean-project

flutter-pub-get:
	cd frontend && flutter pub get

flutter-run:
	cd frontend && flutter run -d chrome

flutter-analyze:
	cd frontend && flutter analyze

backend-run:
	./backendw --host 127.0.0.1 --port 8000 --reload

backend-worker:
	cd backend && .venv/bin/python scripts/run_training_worker.py

enrichment-worker:
	cd backend && .venv/bin/python scripts/run_enrichment_worker.py

setup-ubuntu:
	./scripts/setup_ubuntu_22_04.sh

clean-project:
	./scripts/clean_project.sh
