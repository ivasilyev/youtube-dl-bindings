FROM python:3.15-slim

ARG DEBIAN_FRONTEND=noninteractive

RUN apt-get update && \
    apt-get install \
        --yes \
        aria2 \
        curl \
        python3-socks \
        python3-venv \
        unzip \
        xz-utils && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY . .

SHELL ["/bin/bash", "-c"]

RUN python -m venv venv && \
    source "venv/bin/activate" && \
    pip install \
        --no-cache-dir \
        --requirement "requirements.txt"

RUN curl -sO "https://raw.githubusercontent.com/ivasilyev/Misc/refs/heads/master/linux/ffmpeg/create_m3u_from_short_videos.sh" && \
    chmod +x "create_m3u_from_short_videos.sh"

RUN curl -sO "https://raw.githubusercontent.com/ivasilyev/Misc/refs/heads/master/linux/ffmpeg/remove_broken_video_files.sh" && \
    chmod +x "remove_broken_video_files.sh"

RUN curl -sO "https://raw.githubusercontent.com/ivasilyev/Misc/refs/heads/master/linux/youtube/update_youtube-dl.sh" && \
    chmod +x "update_youtube-dl.sh" && \
    "./update_youtube-dl.sh"

RUN rm -rf /tmp/*

RUN chmod +x run_web_server.sh

ENV PATH="/app/bin:${PATH}"

EXPOSE 8090

CMD ["./run_web_server.sh"]
