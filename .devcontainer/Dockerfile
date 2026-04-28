FROM mcr.microsoft.com/devcontainers/python:3.14

# Switch to user 'dev'
RUN useradd -ms /bin/bash dev
USER dev

WORKDIR /home/dev

# Install Claude Code
RUN curl -v -fsSL https://claude.ai/install.sh | bash
ENV PATH="/home/dev/.local/bin:${PATH}"
