# Constrained source gateway, with private inputs masked by Compose.
# The rootless overlay selects owner-mapped namespace UID 0 at runtime.
FROM ubuntu:24.04
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    git ca-certificates python3 && rm -rf /var/lib/apt/lists/*
COPY repo_gateway.py /usr/local/bin/panolab-repo-gateway.py
COPY github_askpass.py /usr/local/bin/panolab-git-askpass
RUN chmod 0755 /usr/local/bin/panolab-git-askpass
USER 1000:1000
ENTRYPOINT ["python3","-u","/usr/local/bin/panolab-repo-gateway.py"]
