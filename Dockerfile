# docker build --network=host --progress=plain -t youtube-dl-bindings .
# docker run --entrypoint /bin/bash -it --rm youtube-dl-bindings
# docker run --rm -it -p 8090:8090 youtube-dl-bindings .

FROM python:3.15-slim

ARG DEBIAN_FRONTEND=noninteractive
ARG LOGGING_LEVEL="debug"

ENV TOOL_DIR="/opt/youtube-dl-bindings"

RUN apt-get update && \
    apt-get install \
        --yes \
        aria2 \
        curl \
        git \
        python3-socks \
        python3-venv \
        sudo \
        unzip \
        xz-utils && \
    rm -rf /var/lib/apt/lists/*

RUN git clone \
        --depth 1 \
        "https://github.com/ivasilyev/youtube-dl-bindings" \
        "${TOOL_DIR}" && \
    groupadd \
        --gid 1000 \
        docker && \
    useradd \
        --create-home \
        --uid 1000 \
        --gid 1000 \
        --shell "/bin/bash" \
        docker && \
    echo "docker:docker" | chpasswd && \
    echo "docker ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/docker && \
    chmod 0440 "/etc/sudoers.d/docker" && \
    chown -Rv "docker:docker" "${TOOL_DIR}"

USER docker

WORKDIR /opt/youtube-dl-bindings

SHELL ["/bin/bash", "-c"]

RUN python -m venv venv && \
    source "venv/bin/activate" && \
    pip install \
        --no-cache-dir \
        --requirement "requirements.txt" && \
     python "${TOOL_DIR}/updater.py"

RUN curl -sO "https://raw.githubusercontent.com/ivasilyev/Misc/refs/heads/master/linux/ffmpeg/create_m3u_from_short_videos.sh" && \
    chmod +x "create_m3u_from_short_videos.sh"

RUN curl -sO "https://raw.githubusercontent.com/ivasilyev/Misc/refs/heads/master/linux/ffmpeg/remove_broken_video_files.sh" && \
    chmod +x "remove_broken_video_files.sh"

RUN curl -sO "https://raw.githubusercontent.com/ivasilyev/Misc/refs/heads/master/linux/youtube/update_youtube-dl.sh" && \
    chmod +x "update_youtube-dl.sh"

RUN rm -rf /tmp/*

RUN chmod +x run_web_server.sh

ENV PATH="${TOOL_DIR}:${PATH}"

EXPOSE 8090

CMD ["./run_web_server.sh"]
