# Rasa NLU server for Nova Desk intent classification.
#
# Build & run locally:
#   docker build -t nova-rasa rasa
#   docker run --rm -p 5005:5005 nova-rasa
#
# The container trains a model on first start (~2-3 min) and then serves the
# /model/parse endpoint that the FastAPI backend consumes via RASA_SERVER_URL.

FROM rasa/rasa:3.6.20-full

USER root
WORKDIR /app
COPY . /app

# Train the model at build time so the image is ready-to-serve.
# This keeps the container start-up fast.
RUN rasa train --num-threads 4 --quiet

USER 1001
EXPOSE 5005
CMD ["run", "--enable-api", "--cors", "*", "--port", "5005"]
