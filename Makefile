.PHONY: install pipeline pipeline-mumbai train train-mumbai ingest-mumbai api test clean

install:
	pip install --upgrade pip
	pip install -r requirements.txt
	pip install -e .

VENV := $(shell if [ -d ".venv" ]; then echo ".venv/bin/"; fi)
PYTHON := $(VENV)python3
UVICORN := $(VENV)uvicorn
PYTEST := $(VENV)pytest

# Legacy US development pipeline
pipeline:
	$(PYTHON) -m src.data.download
	$(PYTHON) -m src.data.clean
	$(PYTHON) -m src.features.build_features
	$(PYTHON) -m src.models.train_xgboost
	$(PYTHON) -m src.models.predict

# Mumbai/MMR pipeline
ingest-mumbai:
	$(PYTHON) -m src.data.adapters.mumbai_accident_adapter

train-mumbai:
	$(PYTHON) -m src.models.train_mumbai --region mumbai_mmr

pipeline-mumbai: ingest-mumbai train-mumbai

# Legacy US training
train:
	$(PYTHON) -m src.models.train_xgboost
	$(PYTHON) -m src.models.predict

PORT ?= 8001

api:
	RISK_REGION=mumbai_mmr $(UVICORN) api.main:app --host 0.0.0.0 --port $(PORT) --reload


test:
	$(PYTEST) tests/ -v

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	find . -type d -name ".pytest_cache" -exec rm -rf {} +
	find . -type d -name "*.egg-info" -exec rm -rf {} +
	rm -rf cache .coverage htmlcov
	find reports/ -name "*.log" -delete
	find . -type f -name ".DS_Store" -delete
