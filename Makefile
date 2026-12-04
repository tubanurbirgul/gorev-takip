.PHONY: install run test lint format cov demo docker

install:  ## Bağımlılıkları kur
	pip install -r requirements-dev.txt

run:  ## Geliştirme sunucusunu başlat
	python app.py

test:  ## Testleri çalıştır
	pytest

cov:  ## Kapsama raporuyla test
	pytest --cov --cov-report=term-missing

lint:  ## Kod denetimi
	ruff check .

format:  ## Kodu otomatik düzelt
	ruff check --fix .

demo:  ## Demo veritabanı oluştur ve onunla çalıştır
	python seed_demo.py
	DATABASE_PATH=demo_takip.db python app.py

docker:  ## Docker ile çalıştır
	docker compose up --build
