#!/usr/bin/env python3
"""Package Yanji or install it into skill discovery directories."""
import argparse
import os
import shutil
import sys
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

SOURCE = Path(__file__).resolve().parents[1]
NAME = "yanji"
PAYLOAD = ("SKILL.md", "scripts", "assets", "references", "agents")
BUNDLE = (
    "scripts/launch.py", "scripts/clients.py", "scripts/route.py", "assets/route.html",
    "scripts/landscape.py", "scripts/queries.py", "scripts/mutate.py",
    "SKILL.md", "agents/openai.yaml", "references/records.md", "references/visual.md", "references/install.md",
    "assets/dashboard.html", "assets/dashboard.js", "assets/landscape.js", "assets/theme.css", "assets/messages.json",
    "scripts/handoff.py", "scripts/research_tree.py", "scripts/tree_data.py", "scripts/overview.py", "scripts/changes.py",
)


def contents(root, items=PAYLOAD):
    files = {}
    for item in items:
        first = root / item
        for path in ([first] if first.is_file() else sorted(first.rglob("*"))):
            if path.is_file() and "__pycache__" not in path.parts and path.suffix != ".pyc":
                files[path.relative_to(root)] = path
    return files


def verify_source():
    missing = [item for item in BUNDLE if not (SOURCE / item).is_file()]
    if missing:
        raise ValueError("incomplete Yanji source: " + ", ".join(missing))


def package(destination):
    files = contents(SOURCE, BUNDLE)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(destination, "x", compression=ZIP_DEFLATED) as archive:
        for relative, source in files.items():
            archive.write(source, (Path(NAME) / relative).as_posix())


def same_copy(source, destination):
    a, b = contents(source), contents(destination)
    return a.keys() == b.keys() and all(p.read_bytes() == b[k].read_bytes() for k, p in a.items())


def install(base, personal):
    shared = base / ".agents" / "skills" / NAME
    destinations = [shared, base / ".claude" / "skills" / NAME]
    if personal:
        destinations.append(base / ".gemini" / "config" / "skills" / NAME)
    # Inspect every destination before creating anything. Keep other versions and user edits.
    for dst in destinations:
        if not os.path.lexists(dst):
            continue
        expected = SOURCE if personal and dst == shared else shared
        if dst.is_symlink() and (not dst.exists() or dst.resolve() not in (SOURCE, expected.resolve())):
            raise ValueError("a different link already exists: " + str(dst))
        if not dst.is_dir() or not same_copy(SOURCE, dst):
            raise ValueError("a different skill already exists: " + str(dst))
    for dst in destinations:
        if os.path.lexists(dst):
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        target = SOURCE if dst == shared else shared
        if personal or dst != shared:
            try:
                dst.symlink_to(os.path.relpath(target, dst.parent), target_is_directory=True)
                continue
            except NotImplementedError:
                pass
            except OSError:
                if os.name != "nt":
                    raise
        # Workspace copies travel with the repository; Windows can also use copies when symlinks are unavailable.
        with tempfile.TemporaryDirectory(dir=str(dst.parent), prefix=".research-tree-install-") as temp:
            staging = Path(temp) / NAME
            staging.mkdir()
            for rel, src in contents(SOURCE).items():
                (staging / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(str(src), str(staging / rel))
            if os.path.lexists(dst):
                raise FileExistsError(str(dst))
            staging.rename(dst)
    return destinations


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group(required=True)
    options.add_argument("--user", action="store_true", help="link this unpacked skill for the local user")
    options.add_argument("--project", type=Path, help="install a portable copy for one project")
    options.add_argument("--package", type=Path, metavar="ZIP", help="create a standalone Yanji ZIP")
    args = parser.parse_args()
    try:
        verify_source()
        if args.package is not None:
            destination = args.package.expanduser()
            package(destination)
            print(destination)
            return
        base = Path.home() if args.user else args.project.expanduser().resolve()
        for path in install(base, args.user):
            print(path)
    except (OSError, ValueError) as exc:
        sys.exit("research-tree: " + str(exc))


if __name__ == "__main__":
    main()
