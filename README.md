# scc-vscode-jupyterhub

A thin web app for JupyterHub admins to add a VS Code option that connects to the job's node with [Remote - SSH](https://code.visualstudio.com/docs/remote/ssh). A legacy [Remote Tunnel](https://code.visualstudio.com/docs/remote/tunnels) mode is still included.

## Overview

The JupyterHub job holds a Slurm allocation and runs a Tornado server that does OAuth against JupyterHub and serves one page (`share/index.html`). The page has a `vscode://` link that opens VS Code connected to the job's node over SSH.

The page comes in two versions, chosen from the browser's address: users inside the site network (`INTERNAL_NETWORK` in `bin/serve.py`) connect to the node directly, and everyone else first activates an SSH key for the gateway. `?network=internal` or `?network=external` shows the other version. Each version links to its own setup guide on the FI wiki.

The link opens a copy of `share/welcome.md` in `VSCODEHUB_RUNTIME_DIR`. This starts VS Code with no workspace open. This prevents filesystem crawls by choosing a directory such as the user's home dir as a workspace. `vscode://` links always appear to open a workspace unless a specific file is given, so this is our workaround.

`bin/vscode-ssh-info` prints how to connect to the current node over SSH, for a JupyterLab launcher entry.

### Remote Tunnel mode

If `VSCODEHUB_OPT=tunnel`, `bin/serve.py` hands off to `bin/serve_tunnel.py`. That starts the VS Code CLI's tunnel and serves a page with the CLI's output (`share/tunnel.html`), which users follow to authenticate via GitHub or Microsoft. Logs go to users' `$HOME/.vscodehub` directory. The tunnel is started through `bin/vscode-cli-launch`.

## Setup
JupyterHub must be set up with an option to launch the `bin/serve.py` script. At FI, this is done with a semi-custom modification of the JupyterHub `config.py`, providing a drop-down to users. The details will probably vary from site to site.

This script expects the following environment variables to be set:
- `JUPYTERHUB_SERVICE_PREFIX`, `JUPYTERHUB_OAUTH_CALLBACK_URL`, `JUPYTERHUB_SERVICE_URL`: standard JupyterHub environment variables used by the web app. Additional JupyterHub variables may be used by the `jupyterhub.services.auth` package.
- `VSCODEHUB_RUNTIME_DIR`: where the page is staged. At FI, we set this to `/dev/shm/$SLURM_JOB_ID`. We set this in JupyterHub rather than the vscodehub scripts, since we additionally wrap the server in a `noslurm` shim that strips any `SLURM_*` variables from the environment. This is so that users can invoke `salloc`, `srun`, `sbatch`, etc, from within a VS Code server without the usual pitfalls of nested Slurm invocations. This may or may not be desired at all sites.
- `VSCODEHUB_JOB_END_TIME`: optional. The job's end time as a Unix timestamp, shown on the page. At FI, we set this to `$SLURM_JOB_END_TIME` in JupyterHub, for the same reason.
- `VSCODEHUB_OPT`: `tunnel` runs Remote Tunnel mode; anything else, or unset, serves the Remote - SSH page.
- For Remote Tunnel mode: `HOME`, for the logs, and `VSCODEHUB_CLUSTER`, used to name the tunnel.

For the Remote - SSH page, compute nodes must accept SSH from users' machines, typically through a jump host, and only while the user has a job there (`pam_slurm_adopt`). The link uses the node's short hostname; users' SSH config, documented on the FI wiki, matches those names and routes the connection through the gateway or directly. The hub's proxy must pass the browser's address in `X-Real-Ip` or `X-Forwarded-For`, as configurable-http-proxy does by default. The FIDO and wiki links in `share/index.html` are specific to FI.

For Remote Tunnel mode, the `code` VS Code Standalone CLI must be downloaded and made available to `bin/vscode-cli-launch`, in the location `bin/code` by default. For example: `curl -L 'https://code.visualstudio.com/sha/download?build=stable&os=cli-alpine-x64' | tar -xz`. See the VS Code [download](https://code.visualstudio.com/download) page for other options.

There are a few site-specific references to "FI" and "rusty" in these scripts, but it should be easy to adapt these to any environment.

## License
Apache License, Version 2.0

Copyright 2025-2026 Simons Foundation
