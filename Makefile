# Usage: make all  (on Windows without GNU make: mingw32-make all)
PY = uv run python -m

.PHONY: all data clean-data features eda train export web-dev web-build

all: data features train export

data:
	$(PY) pipeline.download

clean-data: data
	$(PY) pipeline.clean

features: clean-data
	$(PY) pipeline.features

eda:
	uv run jupyter nbconvert --to notebook --execute --inplace notebooks/eda.ipynb

train:
	$(PY) pipeline.train

export:
	$(PY) pipeline.export

web-dev:
	cd web && npm install && npm run dev

web-build:
	cd web && npm ci && npm run build
