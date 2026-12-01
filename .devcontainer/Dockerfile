FROM mcr.microsoft.com/devcontainers/base:ubuntu-24.04

RUN apt-get update && apt-get install -y --no-install-recommends \
  curl wget git jq python3 python3-pip python3-full python3.12-venv nmap gobuster \
  openjdk-17-jre-headless unzip ca-certificates \
  && rm -rf /var/lib/apt/lists/*

# Go toolchain for ProjectDiscovery tools
RUN curl -sL https://go.dev/dl/go1.23.0.linux-amd64.tar.gz -o /tmp/go.tgz \
  && tar -C /usr/local -xzf /tmp/go.tgz && rm /tmp/go.tgz
ENV PATH=/usr/local/go/bin:/home/vscode/go/bin:$PATH
