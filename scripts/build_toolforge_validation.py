"""Build the ASCII PowerShell/SSH upload bundle from the current local code."""

import argparse
import base64
import hashlib
from io import BytesIO
from pathlib import Path
import textwrap
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
FILES = (
    "backend/wikimetron/__init__.py",
    "backend/wikimetron/api/__init__.py",
    "backend/wikimetron/api/main.py",
    "backend/wikimetron/api/worker.py",
    "backend/wikimetron/article_analysis.py",
    "backend/wikimetron/corpus.py",
    "backend/wikimetron/tasks.py",
    "backend/wikimetron/transport.py",
    "backend/wikimetron/metrics/__init__.py",
    "backend/wikimetron/metrics/cite_unseen.py",
    "scripts/probe_enterprise.py",
    "scripts/test_toolforge_resume.py",
    "license.md",
    "TOOLFORGE-ENTERPRISE.md",
)

INSTALLER = """# WikiRepere Toolforge validation bundle (generated from the local source)
import base64
import hashlib
import io
import os
from pathlib import Path
import pwd
import shlex
import tempfile
from zipfile import ZipFile

account = pwd.getpwuid(os.geteuid())
if not account.pw_name.startswith("tools."):
    raise SystemExit("Run under the tool account using become.")
payload = base64.b64decode(PAYLOAD)
if hashlib.sha256(payload).hexdigest() != DIGEST:
    raise SystemExit("Bundle corrupted in transit.")
destination = Path(tempfile.mkdtemp(prefix="wikirepere-validation-", dir=account.pw_dir))
with ZipFile(io.BytesIO(payload)) as archive:
    for name in archive.namelist():
        target = (destination / name).resolve()
        target.relative_to(destination.resolve())
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(archive.read(name))
print("WR=" + shlex.quote(str(destination)))
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    buf = BytesIO()
    with ZipFile(buf, "w", ZIP_DEFLATED) as archive:
        for name in FILES:
            source = (ROOT / name).read_bytes()
            archive.writestr(name, source.removeprefix(b"\xef\xbb\xbf").replace(b"\r\n", b"\n"))
        runner = (ROOT / "scripts/run_toolforge_validation.sh").read_text(encoding="utf-8-sig")
        archive.writestr("run.sh", runner)
        archive.writestr("requirements-smoke.txt", "\n".join((
            "fastapi==0.167.0", "pydantic==2.10.1", "requests==2.31.0",
            "beautifulsoup4==4.12.3", "mwparserfromhell==0.6.6", "",
        )))
    compressed = buf.getvalue()
    encoded = base64.b64encode(compressed).decode("ascii")
    payload = "\n".join(f"    {chunk!r}" for chunk in textwrap.wrap(encoded, width=88))
    output = f"DIGEST = {hashlib.sha256(compressed).hexdigest()!r}\nPAYLOAD = (\n{payload}\n)\n\n{INSTALLER}"
    compile(output, str(args.output), "exec")
    args.output.parent.mkdir(exist_ok=True, parents=True)
    args.output.write_text(output, encoding="ascii", newline="\n")


if __name__ == "__main__":
    main()
