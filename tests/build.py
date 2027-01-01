"""Pack the release ZIP. Writes dist/shared-desk-VERSION.zip."""
import os
import re
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
with open(os.path.join(ROOT, "skill", "shared-desk", "scripts", "desk.py"), encoding="utf-8") as f:
    VERSION = re.search(r'^VERSION = "(.+)"', f.read(), re.M)[1]


def under(folder):
    for base, folders, names in os.walk(os.path.join(ROOT, folder)):
        folders[:] = sorted(d for d in folders if d != "__pycache__")
        for name in sorted(names):
            path = os.path.join(base, name)
            yield path, os.path.relpath(path, ROOT).replace(os.sep, "/")


def put(archive, path, name):
    info = zipfile.ZipInfo(name, (2027, 1, 1, 12, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = 0o644 << 16
    with open(path, "rb") as file:
        archive.writestr(info, file.read())


dist = os.path.join(ROOT, "dist")
os.makedirs(dist, exist_ok=True)
skill = os.path.join(dist, "shared-desk-skill.zip")
with zipfile.ZipFile(skill, "w") as archive:
    for path, name in under("skill"):
        put(archive, path, name[len("skill/"):])
with zipfile.ZipFile(os.path.join(dist, f"shared-desk-{VERSION}.zip"), "w") as archive:
    top = f"shared-desk-{VERSION}/"
    put(archive, skill, top + "shared-desk-skill.zip")
    for name in ("GUIDE.md", "SCHEDULED TASKS.md"):
        put(archive, os.path.join(ROOT, "docs", name), top + name)
    for name in ("README.md", "RESULT.md", "LICENSE", "upgrade-rules.json"):
        put(archive, os.path.join(ROOT, name), top + name)
    for folder in ("Claude desk", "examples", "test-report", "skill", "tests"):
        for path, name in under(folder):
            put(archive, path, top + name)
print("\n".join(f"{os.path.getsize(os.path.join(dist, n)):>8} {n}" for n in sorted(os.listdir(dist))))
