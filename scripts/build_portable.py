"""Package only the offline reader and a verified CPython Windows x64 runtime."""
import argparse
import hashlib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
# https://www.python.org/downloads/release/python-31411/
SHA256 = "52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964"
FILES = ("scripts/launch.py", "scripts/clients.py", "scripts/route.py", "scripts/tree_data.py",
         "scripts/landscape.py", "scripts/mutate.py", "assets/route.html")


def build(runtime, target):
    if hashlib.sha256(runtime.read_bytes()).hexdigest() != SHA256:
        raise ValueError("Expected python-3.14.11-embed-amd64.zip from python.org")
    target.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(runtime) as python, ZipFile(target, "x") as bundle:
        def put(name, data):
            info = ZipInfo("Yanji/" + name, (2026, 1, 1, 0, 0, 0))
            info.create_system = 0
            bundle.writestr(info, data, compress_type=ZIP_DEFLATED)

        for name in FILES:
            put(name, (ROOT / name).read_bytes())
        cmd = (ROOT / "Choose-Project.cmd").read_bytes()
        put("Yanji.cmd", cmd.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        connect = (ROOT / "Connect.cmd").read_bytes()
        put("Connect.cmd", connect.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        for name in python.namelist():
            data = python.read(name)
            if name == "python314._pth":
                data += b"\r\n..\\scripts\r\n"
            put("runtime/" + name, data)
    with ZipFile(target) as z:
        if z.testzip():
            raise ValueError("Archive failed verification")
    print(hashlib.sha256(target.read_bytes()).hexdigest(), target.name)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("runtime", type=Path)
    cli.add_argument("target", type=Path)
    args = cli.parse_args()
    build(args.runtime, args.target)
