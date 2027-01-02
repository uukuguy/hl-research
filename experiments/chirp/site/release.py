"""Pack an offline research edition using an explicit allowlist."""

import hashlib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
TOP = ["HL-Chirp.html", "HL-Chirp.mp4", "HL-Chirp.pdf"]


def sources():
    for name in TOP:
        yield name, Path(name)
    for path in sorted(ROOT.iterdir()):
        if path.is_file() and path.suffix in (".py", ".md", ".txt", ".c"):
            yield path.name, path
    for d, suffixes in {
        "cpu": {".c", ".wasm", ".mjs"},
        "evidence": {".json", ".gz"},
        "site": {".js", ".py", ".html", ".css"},
    }.items():
        for path in sorted((ROOT / d).iterdir()):
            if path.is_file() and path.suffix in suffixes:
                yield str(path.relative_to(ROOT)), path
    import json

    index = Path("clips/manifest.json")
    manifest = json.loads(index.read_bytes())
    if len(manifest["records"]) != 295:
        raise ValueError("full input collection required")
    yield str(index), index
    for r in manifest["records"]:
        path = index.parent / r["split"] / (r["id"] + ".f32")
        if hashlib.sha256(path.read_bytes()).hexdigest() != r["sha256"]:
            raise ValueError(path)
        yield str(path), path


def main():
    sums = []

    def write(z, name, data):
        if name.startswith("/") or ".." in Path(name).parts:
            raise ValueError(name)
        info = ZipInfo("HL-Chirp/" + name, (2027, 1, 2, 0, 0, 0))
        info.external_attr = 0o100644 << 16
        z.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=5)

    with ZipFile("HL-Chirp.zip", "w") as z:
        for name, path in sources():
            buf = path.read_bytes()
            write(z, name, buf)
            sums.append(hashlib.sha256(buf).hexdigest() + "  " + name)
        write(z, "SHA256SUMS", ("\n".join(sums) + "\n").encode())
    with ZipFile("HL-Chirp.zip") as z:
        if z.testzip() or len(z.namelist()) != len(set(z.namelist())):
            raise ValueError("archive integrity error")
        print(len(z.namelist()), Path("HL-Chirp.zip").stat().st_size)


if __name__ == "__main__":
    main()
