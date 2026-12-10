"""
Serve a JupyterHub page with a link that opens VS Code on this node over Remote-SSH.
"""

import argparse
import os
import runpy
import shutil
import socket
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import quote, urlparse

from jupyterhub.services.auth import HubOAuthCallbackHandler, HubOAuthenticated
from jupyterhub.utils import url_path_join
from tornado.httpserver import HTTPServer
from tornado.ioloop import IOLoop
from tornado.template import Template
from tornado.web import Application, RedirectHandler, StaticFileHandler, authenticated

ROOTDIR = Path(__file__).resolve().parents[1]
HTML_TEMPLATE_FILE = ROOTDIR / "share" / "index.html"
WELCOME_FILE = ROOTDIR / "share" / "welcome.md"
# Users' ssh config (from the wiki) matches nodes in this domain
SSH_DOMAIN = "flatironinstitute.org"
VSCODEHUB_RUNTIME_DIR = Path(os.environ["VSCODEHUB_RUNTIME_DIR"])


class HubOAuthenticatedStaticFileHandler(HubOAuthenticated, StaticFileHandler):
    @authenticated
    def prepare(self, *args, **kwargs):
        return super().prepare(*args, **kwargs)


def vscode_link(host: str, path: Path) -> str:
    # VS Code opens a linked path as a folder (a bare host opens "/") unless it ends in ":<line>".
    # A regular file with ":1" gives a window with no folder; /dev/null opens a workspace named "null"
    return f"vscode://vscode-remote/ssh-remote+{host}{quote(str(path))}:1"


def job_end_time() -> str | None:
    # Optional and only for display: a missing or malformed value must not fail the spawn.
    ts = os.getenv("VSCODEHUB_JOB_END_TIME", "")
    if not ts.isdigit():
        return None
    return datetime.fromtimestamp(int(ts)).astimezone().strftime("%a %b %-d, %H:%M %Z")


def template_params(*, welcome_file: Path) -> dict:
    node = socket.gethostname().split(".")[0]
    host = f"{node}.{SSH_DOMAIN}"
    return {
        "node": node,
        "host": host,
        "vscode_link": vscode_link(host, welcome_file),
        # On the FI VPN, users' ssh config connects to short names directly, without the gateway.
        "vpn_link": vscode_link(node, welcome_file),
        # noslurm strips SLURM_JOB_ID; the hub names the runtime dir after it.
        "job_id": VSCODEHUB_RUNTIME_DIR.name,
        "job_end": job_end_time(),
    }


def stage_resources(*, outdir: Path):
    outdir.mkdir(parents=True, exist_ok=True)

    # Link a copy outside the git checkout: in a window with no folder, VS Code's git
    # extension opens the repository around any open file.
    welcome_file = outdir / WELCOME_FILE.name
    shutil.copyfile(WELCOME_FILE, welcome_file)

    template = Template(HTML_TEMPLATE_FILE.read_text())
    html_content = template.generate(**template_params(welcome_file=welcome_file))
    (outdir / HTML_TEMPLATE_FILE.name).write_bytes(html_content)


def serve_webpage(*, servedir: Path, port: int, default_filename: str):
    prefix = os.environ["JUPYTERHUB_SERVICE_PREFIX"].rstrip("/")
    oauth_callback_url = os.getenv(
        "JUPYTERHUB_OAUTH_CALLBACK_URL",
        url_path_join(
            prefix,
            "oauth_callback",
        ),
    )
    app = Application(
        [
            (oauth_callback_url, HubOAuthCallbackHandler),
            (prefix, RedirectHandler, {"url": prefix + "/"}),
            (
                url_path_join(prefix, r"(.*)"),
                HubOAuthenticatedStaticFileHandler,
                {
                    "path": str(servedir),
                    "default_filename": default_filename,
                },
            ),
        ],
        cookie_secret=os.urandom(32),
    )

    http_server = HTTPServer(app)
    url = urlparse(os.environ["JUPYTERHUB_SERVICE_URL"])

    http_server.listen(port, url.hostname)

    IOLoop.current().start()


def main(*, port: int):
    stage_resources(outdir=VSCODEHUB_RUNTIME_DIR)
    serve_webpage(
        servedir=VSCODEHUB_RUNTIME_DIR,
        default_filename=HTML_TEMPLATE_FILE.name,
        port=port,
    )


if __name__ == "__main__":
    # Only the hub's "VS Code Server (debug)" option sets VSCODEHUB_CLI_ARGS; without it, serve
    # the tunnel page.
    if not os.getenv("VSCODEHUB_CLI_ARGS"):
        runpy.run_path(
            str(Path(__file__).with_name("serve_tunnel.py")), run_name="__main__"
        )
        sys.exit()

    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    main(port=args.port)
