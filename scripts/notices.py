"""Rebuild the bundled third-party notices from the release environment."""
from importlib.metadata import distribution
from pathlib import Path
import sys

root = Path(__file__).resolve().parent.parent
licenses = ["GDUT Course Assistant | Third-party licenses", "CPython " + sys.version.split()[0], (Path(sys.base_prefix) / "LICENSE.txt").read_text("utf-8")]
for name in sorted("""annotated-types anyio certifi click colorama dnspython email-validator
fastapi gduter-py h11 httpcore httpx idna packaging pycryptodome pydantic pydantic_core
starlette typing-inspection typing_extensions uvicorn""".split()):
    dist = distribution(name)
    paths = [f for f in dist.files if "LICENSE" in f.name]
    if not paths:
        raise RuntimeError(name)
    licenses.append(f"{name} {dist.version}")
    for f in paths:
        licenses.append(dist.locate_file(f).read_text("utf-8"))
(root / "THIRD-PARTY.txt").write_text(
    "\n".join(line.rstrip() for line in "\n\n".join(licenses).splitlines()).rstrip() + "\n",
    encoding="utf-8", newline="\n"
)
