#!/usr/bin/env python3
"""Open a project without requiring a Git repository, client configuration or server."""

import argparse
import hashlib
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


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder", nargs="?", help="project directory (default: folder picker)")
    ap.add_argument("--no-open", action="store_true")
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    path = args.folder or choose()
    if not path:
        return
    repo = Path(path).expanduser().resolve()
    if not repo.is_dir():
        ap.error("Please select a folder")
    suffix = hashlib.sha256(os.fsencode(str(repo))).hexdigest()[:12]
    name = "route.html" if repo == ROOT else "route-" + suffix + ".html"
    out = args.out or ROOT / "dist" / name
    data = render(repo, out)
    print("{} · {} nodes · {} warnings".format(out.resolve(), len(data["nodes"]), len(data["warnings"])))
    if not args.no_open:
        webbrowser.open(out.resolve().as_uri())


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit("Yanji: " + str(exc))
