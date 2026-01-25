# scc-vscode-jupyterhub

A thin web app for JupyterHub admins to add a VS Code [Remote Tunnel](https://code.visualstudio.com/docs/remote/tunnels) option.

## Overview

This web app facilitates launching a VS Code Remote Tunnel server via a JupyterHub web interface. This can be a convenient way for users to run VS Code on a cluster node, especially for interactive tasks like running notebooks.

The web app runs a Tornado server that does OAuth against JupyterHub, starts the VS Code CLI, and displays a simple HTML landing page with the CLI's output. Users use the CLI's output to authenticate via GitHub, Microsoft, or whatever else the VS Code supports. Logs go to users' `$HOME/.vscodehub` directory.

## Setup
JupyterHub must be set up with an option to launch the `bin/serve.py` script. At FI, this is done with a semi-custom modification of the JupyterHub `config.py`, providing a drop-down to users. The details will probably vary from site to site.

This script expects the following environment variables to be set:
- `HOME`: for the logs
- `JUPYTERHUB_SERVICE_PREFIX`, `JUPYTERHUB_OAUTH_CALLBACK_URL`, `JUPYTERHUB_SERVICE_URL`: standard JupyterHub environment variables used by the web app. Additional JupyterHub variables may be used by the `jupyterhub.services.auth` package.
- `VSCODEHUB_CLI_ARGS`: additional args to append to the CLI invocation. Optional.
- `VSCODEHUB_CLUSTER`: used to name the tunnel
- `VSCODEHUB_RUNTIME_DIR`: at FI, we set this to `/dev/shm/$SLURM_JOB_ID`. We set this in JupyterHub rather than the vscodehub scripts, since we additionally wrap the server in a `noslurm` shim that strips any `SLURM_*` variables from the environment. This is so that users can invoke `salloc`, `srun`, `sbatch`, etc, from within a VS Code server without the usual pitfalls of nested Slurm invocations. This may or may not be desired at all sites.

The `code` VS Code Standalone CLI must be downloaded and made available to `code-runner.sh`, in the location `bin/code` by default. For example: `curl -L 'https://code.visualstudio.com/sha/download?build=stable&os=cli-alpine-x64' | tar -xz`. See the VS Code [download](https://code.visualstudio.com/download) page for other options.

There are a few site-specific references to "FI" and "rusty" in these scripts, but it should be easy to adapt these to any environment.

## License
Apache License, Version 2.0

Copyright 2025-2026 Simons Foundation
