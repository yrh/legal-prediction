# Uruchomienie bez instalowania niczego lokalnie:
#   docker build -t legal-prediction .
#   docker run --rm legal-prediction                      # kontrola K1–K5 + testy
#   docker run --rm -v "$PWD/moje:/dane" legal-prediction \
#       python walidator/walidator_egzekucji.py --sprawy /dane/sprawy.json --zdarzenia /dane/zdarzenia.csv
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends g++ cmake make \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd -m lp && chown -R lp /app
USER lp
CMD ["sh", "-c", "python -m pytest -q && python bezpieczenstwo/kontrola.py && cmake -S cpp -B /tmp/b >/dev/null && cmake --build /tmp/b >/dev/null && ctest --test-dir /tmp/b --output-on-failure"]
