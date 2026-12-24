.PHONY: up down logs test lint run

up:      ## Levanta Airflow en http://localhost:8080
	docker compose up -d --build

down:    ## Apaga todo
	docker compose down

logs:    ## Sigue los logs del scheduler
	docker compose logs -f airflow-scheduler

run:     ## Corre el DAG como la corrida programada de ese día (procesa el día anterior): make run DIA=2026-12-15
	docker compose exec airflow-scheduler airflow dags test bcra_diario $(DIA)T03:00:00+00:00

test:    ## Tests unitarios
	pytest

lint:    ## Estilo y docstrings
	ruff check .
