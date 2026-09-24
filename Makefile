.PHONY: install pipeline train api test clean

install:
	pip install --upgrade pip
	pip install -r requirements.txt
	pip install -e .

pipeline:
	python -m src.data.download
	python -m src.data.clean
	python -m src.features.build_features
	python -m src.models.train_xgboost
	python -m src.models.predict

train:
	python -m src.models.train_xgboost
	python -m src.models.predict

api:
	uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload

test:
	pytest tests/ -v

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	find . -type d -name ".pytest_cache" -exec rm -rf {} +
	find . -type d -name "*.egg-info" -exec rm -rf {} +
