#!/usr/bin/env python3
"""Open a project without requiring a Git repository, client configuration or server."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import webbrowser

sys.dont_write_bytecode = True
from route import render

ROOT = Path(__file__).resolve().parents[1]


def choose():
    if os.name == "nt":
        # The embeddable CPython distribution has no Tcl/Tk. No project input
        # is interpolated into this static chooser.
        script = """
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Add-Type -AssemblyName System.Windows.Forms
$picker = New-Object System.Windows.Forms.FolderBrowserDialog
$picker.Description = 'Yanji - choose a research project'
$picker.ShowNewFolderButton = $false
if ($picker.ShowDialog() -eq 'OK') { [Console]::Write($picker.SelectedPath) }
$picker.Dispose()
"""
        shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
        value = subprocess.check_output([str(shell), "-NoProfile", "-STA", "-Command", script])
        return value.decode("utf-8-sig")
    try:
        from tkinter import Tk, filedialog

        root = Tk()
        root.withdraw()
        try:
            return filedialog.askdirectory(title="研迹 · 选择科研项目")
        finally:
            root.destroy()
    except (ImportError, RuntimeError) as exc:
        raise ValueError("Pass a folder as the first argument to launch.py") from exc


def output_dir():
    """Keep installed reports out of the target repository and package directory."""
    base = os.environ.get("YANJI_OUTPUT_DIR")
    if base:
        return Path(base).expanduser()
    if os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        return Path(os.environ["LOCALAPPDATA"]) / "Yanji" / "reports"
    return Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "yanji"


def main(installed=False):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder", nargs="?", help="project directory (default: folder picker)")
    ap.add_argument("--version", action="version", version="yanji 0.2.0")
    clients = ap.add_mutually_exclusive_group()
    targets = "all or comma-separated codex,claude,antigravity,agy,dsh"
    clients.add_argument("--setup", metavar="CLIENTS", help="create project skills for " + targets)
    clients.add_argument("--check", metavar="CLIENTS", help="inspect project skill files for " + targets)
    ap.add_argument("--json", action="store_true", help="print the output path and counts without opening a browser")
    ap.add_argument("--no-open", action="store_true")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    if (args.setup is not None or args.check is not None) and args.out is not None:
        ap.error("--out cannot be combined with --setup or --check")
    path = args.folder or choose()
    if not path:
        return
    repo = Path(path).expanduser().resolve()
    if not repo.is_dir():
        ap.error("Please select a folder")
    if args.setup is not None or args.check is not None:
        from clients import configure, describe
        install = args.setup is not None
        result = configure(repo, args.setup if install else args.check, install)
        describe(result, args.json)
        if not result["ok"]:
            raise SystemExit(1)
        return
    suffix = hashlib.sha256(os.fsencode(str(repo))).hexdigest()[:12]
    name = "route.html" if repo == ROOT else "route-" + suffix + ".html"
    out = args.out or (output_dir() if installed else ROOT / "dist") / name
    data = render(repo, out)
    if args.json:
        print(json.dumps(dict(path=str(out.resolve()), nodes=len(data["nodes"]), warnings=len(data["warnings"]),
                              commits=len(data["git"].get("commits", [])), changes=len(data["git"].get("changes", [])),
                              git_error=data["git"].get("error", ""))))
        return
    print("{} · {} nodes · {} warnings".format(out.resolve(), len(data["nodes"]), len(data["warnings"])))
    if not args.no_open:
        webbrowser.open(out.resolve().as_uri())


def entry(installed=False):
    try:
        main(installed)
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit("Yanji: " + str(exc))


if __name__ == "__main__":
    entry()
