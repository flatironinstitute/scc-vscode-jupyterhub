"""
Serve a JupyterHub page with a link that opens VS Code on this node over Remote-SSH.
"""

import argparse
import ipaddress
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
from tornado.web import (
    Application,
    HTTPError,
    RedirectHandler,
    RequestHandler,
    authenticated,
)

ROOTDIR = Path(__file__).resolve().parents[1]
HTML_TEMPLATE_FILE = ROOTDIR / "share" / "index.html"
WELCOME_FILE = ROOTDIR / "share" / "welcome.md"
# Browsers on the FI network (wired, FI wifi, VPN) reach the hub from these addresses.
INTERNAL_NETWORK = ipaddress.ip_network("10.0.0.0/8")
VSCODEHUB_RUNTIME_DIR = Path(os.environ["VSCODEHUB_RUNTIME_DIR"])


def is_internal(remote_ip: str) -> bool:
    try:
        return ipaddress.ip_address(remote_ip) in INTERNAL_NETWORK
    except ValueError:
        return False


class PageHandler(HubOAuthenticated, RequestHandler):
    def initialize(self, *, template: Template, params: dict):
        self.template = template
        self.params = params

    @authenticated
    def get(self, path: str):
        if path:
            raise HTTPError(404)
        # ?network=internal|external forces a page. ?network=check, from the setup box's "I'm
        # connected" button, detects as usual and says so if the address is still external.
        requested = self.get_argument("network", "")
        detected_internal = is_internal(self.request.remote_ip)
        internal = requested == "internal" or (
            requested != "external" and detected_internal
        )
        self.finish(
            self.template.generate(
                internal=internal,
                detected_internal=detected_internal,
                recheck_failed=requested == "check" and not internal,
                **self.params,
            )
        )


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
    # Short name: users' ssh config (from the wiki) matches worker* and pcn-* and picks the route.
    # Popeye's nodes have no DNS outside popeye.
    node = socket.gethostname().split(".")[0]
    return {
        "node": node,
        "vscode_link": vscode_link(node, welcome_file),
        # noslurm strips SLURM_JOB_ID; the hub names the runtime dir after it.
        "job_id": VSCODEHUB_RUNTIME_DIR.name,
        "job_end": job_end_time(),
    }


def stage_welcome_file(*, outdir: Path) -> Path:
    # Link a copy outside the git checkout: in a window with no folder, VS Code's git
    # extension opens the repository around any open file.
    outdir.mkdir(parents=True, exist_ok=True)
    welcome_file = outdir / WELCOME_FILE.name
    shutil.copyfile(WELCOME_FILE, welcome_file)
    return welcome_file


def make_app(*, welcome_file: Path) -> Application:
    prefix = os.environ["JUPYTERHUB_SERVICE_PREFIX"].rstrip("/")
    oauth_callback_url = os.getenv(
        "JUPYTERHUB_OAUTH_CALLBACK_URL",
        url_path_join(
            prefix,
            "oauth_callback",
        ),
    )
    return Application(
        [
            (oauth_callback_url, HubOAuthCallbackHandler),
            (prefix, RedirectHandler, {"url": prefix + "/"}),
            (
                url_path_join(prefix, r"(.*)"),
                PageHandler,
                {
                    "template": Template(HTML_TEMPLATE_FILE.read_text()),
                    "params": template_params(welcome_file=welcome_file),
                },
            ),
        ],
        cookie_secret=os.urandom(32),
    )


def main(*, port: int):
    app = make_app(welcome_file=stage_welcome_file(outdir=VSCODEHUB_RUNTIME_DIR))

    # xheaders: the hub's proxy passes the browser's address in X-Real-Ip / X-Forwarded-For.
    http_server = HTTPServer(app, xheaders=True)
    url = urlparse(os.environ["JUPYTERHUB_SERVICE_URL"])
    http_server.listen(port, url.hostname)

    IOLoop.current().start()


if __name__ == "__main__":
    # The hub's deprecated tunnel option sets VSCODEHUB_OPT=tunnel.
    if os.getenv("VSCODEHUB_OPT") == "tunnel":
        runpy.run_path(
            str(Path(__file__).with_name("serve_tunnel.py")), run_name="__main__"
        )
        sys.exit()

    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    main(port=args.port)
