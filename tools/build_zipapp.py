"""Build a reproducible, standalone Python application from the trusted source tree."""
import argparse
import io
import os
from pathlib import Path
import tempfile
import zipfile


def build():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new .pyz path")
    destination = parser.parse_args().output
    root = Path(__file__).resolve().parents[1]
    modules = ["__init__", "__main__", "cli", "contracts", "files"]
    source = {
        "__main__.py": b"from aet.cli import main\nraise SystemExit(main())\n",
        "LICENSE": (root / "LICENSE").read_bytes(),
    }
    for module in modules:
        name = f"aet/{module}.py"
        source[name] = (root / name).read_bytes()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in sorted(source.items()):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data)
    try:
        # Publish only a complete archive. The link operation cannot replace an
        # existing destination, even if another builder finishes concurrently.
        with tempfile.NamedTemporaryFile(dir=destination.parent) as pending:
            pending.write(buffer.getbuffer())
            pending.flush()
            os.link(pending.name, destination)
    except FileExistsError:
        parser.exit(1, "Destination exists. Choose a new output path.\n")
    except OSError:
        parser.exit(1, "Build failed. Check free space and use a writable local directory supporting hard links.\n")


if __name__ == "__main__":
    build()
