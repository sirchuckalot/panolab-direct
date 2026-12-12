# Native service packaging. Build context is docker/.
# Each runtime target requires its approved local base from Compose. The
# scratch defaults keep unused stages syntactically valid and fail if selected.
ARG MODERN_BASE_IMAGE=scratch
ARG ISE_BASE_IMAGE=scratch
ARG GIT_IMAGE=scratch

# Use the existing Go toolchain and the committed checksum-locked module graph.
FROM golang:1.26-bookworm AS build
WORKDIR /src
COPY ise14/mcp/go.mod ise14/mcp/go.sum ./
RUN go mod download && go mod verify
ENV CGO_ENABLED=0 GOOS=linux GOARCH=amd64
COPY control/mcp/*.go ./manager/
COPY ise14/mcp/*.go ./worker/
RUN go build -mod=readonly -buildvcs=false -trimpath -o /panolab-manager ./manager && \
    go build -mod=readonly -buildvcs=false -trimpath -ldflags="-s -w" -o /panolab-ise-mcp ./worker

FROM ${GIT_IMAGE} AS access
USER 0:0
# The installed Python image puts Python in /usr/local/bin. Manager uses /usr/bin.
RUN if [ ! -x /usr/bin/python3 ]; then ln -s /usr/local/bin/python3 /usr/bin/python3; fi
COPY --from=build /panolab-manager /usr/local/bin/panolab-manager
COPY control/repo_gateway.py /usr/local/bin/panolab-repo-gateway.py
COPY --chmod=0755 control/github_askpass.py /usr/local/bin/panolab-git-askpass
COPY control/ise_direct.py control/ise_proxy.py control/ise_staging.py control/ise_history.py /usr/local/bin/
COPY control/manager_with_git.py /usr/local/bin/panolab-manager-with-git.py
WORKDIR /repo
ENTRYPOINT ["python3","-I","-B","-u","/usr/local/bin/panolab-manager-with-git.py"]

FROM ${MODERN_BASE_IMAGE} AS development
RUN test -x /bin/sh
COPY --from=build /panolab-manager /usr/local/bin/panolab-manager
COPY control/ise_proxy.py /usr/local/bin/ise_proxy.py

FROM ${ISE_BASE_IMAGE} AS ise
COPY --from=build /panolab-ise-mcp /usr/local/bin/panolab-ise-mcp
COPY --chmod=0755 ise14/entrypoint.sh /usr/local/bin/panolab-ise-entrypoint
COPY ise14/reference_timing.py /usr/local/lib/panolab-ise/reference_timing.py
COPY --from=board timing_check.py /usr/local/lib/panolab-ise/timing_check.py
RUN PYTHONPATH=/usr/local/lib/panolab-ise /usr/bin/python -B -c "import reference_timing"
