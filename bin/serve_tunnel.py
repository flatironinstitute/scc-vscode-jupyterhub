"""
Serve the VS Code CLI (Remote Tunnels) as a JupyterHub service.

bin/serve.py runs this when VSCODEHUB_CLI_ARGS is unset.
"""

# Set up logging to $HOME/.vscodehub/code-tunnel-JOBID.log
import os
import sys
from pathlib import Path

VSCODEHUB_RUNTIME_DIR = Path(os.environ["VSCODEHUB_RUNTIME_DIR"])


def setup_logging(runtime_dir: Path):
    jobid = runtime_dir.name
    logfile = Path(os.environ["HOME"]) / f".vscodehub/code-tunnel-{jobid}.log"
    logfile.parent.mkdir(parents=True, exist_ok=True)
    loghandle = logfile.open("w", buffering=1)  # line buffered
    os.dup2(loghandle.fileno(), sys.stdout.fileno())
    os.dup2(loghandle.fileno(), sys.stderr.fileno())

    logfile_symlink = runtime_dir / "code-tunnel.log"
    runtime_dir.mkdir(parents=True, exist_ok=True)
    logfile_symlink.symlink_to(logfile)


setup_logging(VSCODEHUB_RUNTIME_DIR)

# ruff: noqa: E402
import argparse
import os
import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path
from socket import gethostname
from urllib.parse import urlparse

from jupyterhub.services.auth import HubOAuthCallbackHandler, HubOAuthenticated
from jupyterhub.utils import url_path_join
from tornado.httpserver import HTTPServer
from tornado.ioloop import IOLoop
from tornado.template import Template
from tornado.web import Application, RedirectHandler, StaticFileHandler, authenticated

ROOTDIR = Path(__file__).resolve().parents[1]
HTML_TEMPLATE_FILE = ROOTDIR / "share" / "tunnel.html"
VSCODEHUB_CLUSTER = os.environ["VSCODEHUB_CLUSTER"]


# Define commands to run
@dataclass
class Command:
    command: str
    background: bool = False

    def split(self):
        return shlex.split(self.command)


COMMANDS = [
    Command(
        f"{ROOTDIR}/bin/vscode-cli-launch --name={VSCODEHUB_CLUSTER} {os.getenv('VSCODEHUB_CLI_ARGS', '')}",
        background=True,
    ),
]


# Define web server
class HubOAuthenticatedStaticFileHandler(HubOAuthenticated, StaticFileHandler):
    @authenticated
    def prepare(self, *args, **kwargs):
        return super().prepare(*args, **kwargs)


def start_subprocesses(commands: list[Command]):
    for cmd in commands:
        print(f"$ {cmd.command}", flush=True)
        process = subprocess.Popen(cmd.split())
        # NB we don't care if commands fail
        if not cmd.background:
            process.wait()
            print()


def render_template(*, outdir: Path, template_file: Path):
    template = Template(template_file.read_text())
    html_content = template.generate(hostname=gethostname())
    with (outdir / template_file.name).open("wb") as fp:
        fp.write(html_content)


def stage_resources(*, outdir: Path, template_file: Path):
    outdir.mkdir(parents=True, exist_ok=True)
    render_template(outdir=outdir, template_file=template_file)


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
    stage_resources(
        outdir=VSCODEHUB_RUNTIME_DIR,
        template_file=HTML_TEMPLATE_FILE,
    )
    start_subprocesses(COMMANDS)
    serve_webpage(
        servedir=VSCODEHUB_RUNTIME_DIR,
        default_filename=HTML_TEMPLATE_FILE.name,
        port=port,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    main(port=args.port)
