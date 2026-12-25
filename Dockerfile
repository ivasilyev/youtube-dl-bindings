FROM python:3.10-slim

ARG DEBIAN_FRONTEND=noninteractive

RUN apt-get update && \
    apt-get install \
        --yes \
        aria2 \
        python3-socks \
        python3-venv && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY . .

SHELL ["/bin/bash", "-c"]

#RUN python -m venv venv && \
#    source "venv/bin/activate" && \
#    pip install \
#        --no-cache-dir \
#        --requirement "requirements.txt" && \
#    python updater.py

RUN python -m venv venv && \
    source "venv/bin/activate" && \
    pip install \
        --no-cache-dir \
        --requirement "requirements.txt"

RUN export DL_URL="https://github.com/oven-sh/bun/releases/download/bun-v1.5.0/bun-linux-x64-baseline-profile.zip" && \
    export OUT_DIR="/opt" && \
    aria2c \
        --continue \
        --dir="${OUT_DIR}" \
        --file-allocation=none \
        --max-connection-per-server=$(nproc) \
        --split=$(nproc) \
        "${DL_URL}";

RUN chmod +x run_web_server.sh

EXPOSE 8090

CMD ["./run_web_server.sh"]

