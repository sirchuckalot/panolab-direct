# Trusted local Mermaid rendering in Modern Dev

The owner approved full Chrome for Testing with `--no-sandbox` for rendering
reviewed, self-contained Mermaid files in the existing Modern Dev container.
Use only trusted local `.mmd` files under `/repo` and omit external images,
links, icons and other remote dependencies. Do not render hostile inputs or
use this browser for browsing.

From `/repo` in Modern Dev, given a reviewed `build/example.mmd`:

```sh
panolab-mermaid build/example.mmd build/example.svg
panolab-mermaid build/example.mmd build/example-dark.png dark
```

The wrapper invokes native Mermaid CLI with fixed configs. It accepts
`light` (default) or `dark`, and selects SVG or PNG by the output extension.
Create the output directory under `/repo/build` first and choose a new output
filename. The wrapper stages the render there and publishes the file after
success. Browser profiles and launch settings are local to this command.

Mermaid runs with strict security and root `htmlLabels: false`. Puppeteer uses
headless Chrome over a pipe. Its experimental URL allowlist permits the
bundled HTML entry point and the CLI's intercepted synthetic asset origin.
The pilot rendered through that origin and verified an allowed and denied
request against a temporary loopback listener. Strict mode still allows
Mermaid to emit SVG link elements, so review inputs for URLs before rendering.
The allowlist is best-effort
Chrome request handling. It provides no OS-level filesystem or network
isolation. Disabling Chrome's sandbox removes a browser defense. A compromised
browser could access the container user's writable repository and readable
credential mounts, and could use network or socket interfaces available to
that user. Existing outer container controls continue to apply.

The removable Dockerfile section installs Linux amd64 Node 24.24.0 (npm
11.21.3), Mermaid CLI 12.2.0 (Mermaid 12.4.1), Puppeteer and Puppeteer Core
25.19.0, and full Chrome for Testing 158.0.8127.88. Node's SHA-256 comes from
its published release manifest. The Chrome SHA-256 is PanoLab's measured
integrity pin for the official archive. Puppeteer's pinned revision selects
the browser version. The npm lock records registry tarball integrity and the
install disables lifecycle scripts and browser downloads.

The Ubuntu lock records 66 Noble archive paths, SHA-256 values and package
versions derived from signed index data for the pilot's base. Missing or
changed pinned archives fail the build. The base tag and APT resolution of
additional dependencies still use current Ubuntu data, so this is a lock of
the listed archives and installed versions. Build-time checks cover tool
versions, shared library resolution and font availability. The render pilot
used the pinned Chrome and extracted libraries. The owner-local image build
and post-build render are separate acceptance steps.

From the clean, reviewed checkout on the owner's laptop, use the existing
rootless image builder:

```sh
bash host/build-modern-image.sh "$(pwd -P)" "${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/docker.sock"
```
