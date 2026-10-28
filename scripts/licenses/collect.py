#!/usr/bin/env python3
"""Copy supplied legal documents without changing their bytes; never infer grants."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT / "LICENSES"
SUPPLEMENTAL_LOCK = "firmware/patches/espressif__brookesia_hal_adaptor/0.8.4/audio-candidate-dependencies.json"
COLLECTION_IDENTITIES = "LICENSES/candidate-component-identities.json"
SOURCE_REFERENCES = "LICENSES/component-source-references.json"
LEGAL_NAME = re.compile(r"^(?:licen[cs]e|copying|notice|copyrights?)(?:$|[._-])", re.I)
EXCLUDED_SUFFIXES = {".py", ".c", ".h", ".yaml", ".yml", ".cmake"}
EXTRA_NAMES = {"ftl.txt", "gplv2.txt", "bdf-license.txt", "ofl.txt", "unlicense", "unlicence"}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def legal_name(path: Path):
    return (not any(part in {".git", "__pycache__"} for part in path.parts)
            and path.suffix.lower() not in EXCLUDED_SUFFIXES
            and (LEGAL_NAME.match(path.name) or path.name.lower() in EXTRA_NAMES))


def legal_files(base: Path):
    return sorted(p for p in base.rglob("*") if p.is_file() and legal_name(p.relative_to(base)))


def text_name(path: Path) -> Path:
    # Upstream Markdown licenses are documents, not repository Markdown pages.
    return path.with_name(path.name + ".txt") if path.suffix.lower() in {".md", ".rst"} else path


def lock_components():
    """Read only the stable top-level component/version/hash subset of the lock."""
    result = {}
    current = None
    for line in (ROOT / "firmware/dependencies.lock").read_text().splitlines():
        match = re.fullmatch(r"  ([\w/.-]+):", line)
        if match:
            current = match[1]
            result[current] = {}
        elif current:
            match = re.fullmatch(r"    (version|component_hash): (.+)", line)
            if match:
                result[current][match[1]] = match[2].strip("'\"")
    for relative in (SUPPLEMENTAL_LOCK, COLLECTION_IDENTITIES):
        supplemental = json.loads((ROOT / relative).read_text())
        if supplemental["schema_version"] != 1:
            raise ValueError("Unknown supplementary dependency schema")
        for name, identity in supplemental["dependencies"].items():
            if name in result and result[name] != identity:
                raise ValueError(f"Conflicting supplementary dependency: {name}")
            result[name] = identity
    return result


def component_source(spec: str, locked):
    """Accept only an exact pinned component resolved by Component Manager."""
    name, separator, spelling = spec.partition("=")
    if not separator or name not in locked or not locked[name].get("component_hash"):
        raise ValueError("Component source must be a pinned NAME=PATH")
    directory = Path(spelling).resolve()
    identity = locked[name]
    if (directory / ".component_hash").read_text().strip() != identity["component_hash"]:
        raise ValueError(f"Resolved component hash differs from lock: {name}")
    metadata = (directory / "idf_component.yml").read_text()
    version = re.search(r"^version:\s*([^\n]+)$", metadata, re.M)
    if not version or version[1].strip("'\"") != identity["version"]:
        raise ValueError(f"Resolved component version differs from lock: {name}")
    # The marker and CHECKSUMS are both supplied local files. Bind the latter
    # to an independently verified retained package before trusting its entries.
    # Modern registry pins need not equal the legacy directory hash.
    try:
        references = json.loads((ROOT / SOURCE_REFERENCES).read_text())
    except FileNotFoundError as exc:
        raise ValueError("Missing trusted component source references") from exc
    if references.get("schema_version") != 1:
        raise ValueError("Unknown trusted component source reference schema")
    reference = references.get("components", {}).get(name)
    if (not reference or any(reference.get(key) != identity[key] for key in ("version", "component_hash"))
            or not re.fullmatch(r"[0-9a-f]{64}", reference.get("checksum_manifest_sha256", ""))):
        raise ValueError(f"Missing trusted component source reference for pinned identity: {name}")
    checksum_bytes = (directory / "CHECKSUMS.json").read_bytes()
    if sha(checksum_bytes) != reference["checksum_manifest_sha256"]:
        raise ValueError(f"Resolved component checksum manifest differs from trusted reference: {name}")
    checksums = json.loads(checksum_bytes)
    if checksums.get("version") != "1.0" or checksums.get("algorithm") != "sha256":
        raise ValueError(f"Unknown resolved component checksums: {name}")
    expected = {entry["path"]: entry for entry in checksums["files"]}
    missing = [name for name in expected if legal_name(Path(name)) and not (directory / name).is_file()]
    if missing:
        raise ValueError(f"Resolved component document missing: {name}: {missing}")
    for source in [directory / "idf_component.yml", *legal_files(directory)]:
        entry = expected.get(source.relative_to(directory).as_posix())
        data = source.read_bytes()
        if not entry or len(data) != entry["size"] or sha(data) != entry["hash"]:
            raise ValueError(f"Resolved component document checksum differs: {source}")
    return name, directory


def declared_license(path: Path):
    if not path.is_file():
        return None
    match = re.search(r"^license:\s*([^\n]+)$", path.read_text(), re.M)
    return match[1].strip().strip("'\"") if match else None


def leading_comment(path: Path, count=1) -> bytes:
    data = path.read_bytes()
    end = -2
    for _ in range(count):
        start = end + 2
        while start < len(data) and data[start:start + 1].isspace():
            start += 1
        end = data.find(b"*/", start)
        if data[start:start + 2] != b"/*" or end < 0:
            raise ValueError(f"No leading notice: {path}")
    return data[:end + 2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--idf-path", type=Path, default=os.environ.get("IDF_PATH"))
    parser.add_argument("--check", action="store_true", help="Verify the saved inventory; do not regenerate")
    parser.add_argument("--component-source", action="append", default=[], metavar="NAME=PATH",
                        help="Use an exactly pinned resolved component outside the root cache")
    args = parser.parse_args()
    if args.check:
        manifest = json.loads((DEST / "manifest.json").read_text())
        for item in manifest["documents"]:
            data = (DEST / item["file"]).read_bytes()
            if len(data) != item["bytes"] or sha(data) != item["sha256"]:
                raise SystemExit(f"License copy changed: {item['file']}")
        for relative, expected in manifest["inputs"].items():
            if sha((ROOT / relative).read_bytes()) != expected:
                raise SystemExit(f"Dependency input changed; regenerate licenses: {relative}")
        print(f"Verified {len(manifest['documents'])} license/notice copies")
        return

    idf = args.idf_path
    if not idf or not (idf / "LICENSE").is_file():
        parser.error("Activate ESP-IDF or provide --idf-path to the installed SDK")
    managed = ROOT / "firmware/managed_components"
    npm_base = ROOT / "firmware/runtime_apps/hello"
    if not managed.is_dir() or not (npm_base / "node_modules").is_dir():
        parser.error("Resolve firmware dependencies and run npm ci in firmware/runtime_apps/hello first")

    documents = []
    components = []
    npm_packages = []
    previous_files = set()
    if (DEST / "manifest.json").is_file():
        previous_files = {d["file"] for d in json.loads((DEST / "manifest.json").read_text())["documents"]}

    def add(source: Path, dest: Path, *, source_name=None, kind="verbatim", content=None):
        data = source.read_bytes() if content is None else content
        if any(d["file"] == dest.as_posix() for d in documents):
            raise ValueError(f"Duplicate license destination: {dest}")
        target = DEST / dest
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        documents.append({"file": dest.as_posix(), "source": source_name or source.relative_to(ROOT).as_posix(),
                          "kind": kind, "bytes": len(data), "sha256": sha(data)})

    # Managed components include optional libraries, examples and their notices.
    locked = lock_components()
    sources = {p.name.replace("__", "/", 1): p for p in managed.iterdir() if p.is_dir()}
    overrides = {}
    for spec in args.component_source:
        name, directory = component_source(spec, locked)
        if name in overrides:
            raise ValueError(f"Duplicate resolved component source: {name}")
        overrides[name] = directory
        sources[name] = directory
    for name, directory in sorted(sources.items()):
        canonical = name.replace("/", "__", 1)
        files = legal_files(directory)
        for source in files:
            source_name = (f"$COMPONENT_SOURCE/{canonical}/{source.relative_to(directory).as_posix()}"
                           if name in overrides else None)
            add(source, Path("managed") / canonical / text_name(source.relative_to(directory)), source_name=source_name)
        component = {"name": name, **locked.get(name, {}),
                     "declared_license": declared_license(directory / "idf_component.yml"),
                     "documents": [d["file"] for d in documents if d["file"].startswith(f"managed/{canonical}/")]}
        if name in overrides:
            component["collection_source"] = {"directory": str(directory),
                "component_manifest_sha256": sha((directory / "idf_component.yml").read_bytes()),
                "checksum_manifest_sha256": sha((directory / "CHECKSUMS.json").read_bytes())}
        hash_path = directory / ".component_hash"
        if hash_path.is_file():
            component["materialized_component_hash"] = hash_path.read_text().strip()
        components.append(component)

    # dl_fft declares MIT in metadata but supplies Apache-2.0 source notices.
    # Preserve both original notices without selecting one as the package grant.
    fft_name = "espressif/dl_fft"
    if fft_name in sources:
        directory = sources[fft_name]
        checksums = json.loads((directory / "CHECKSUMS.json").read_text())
        expected = {entry["path"]: entry for entry in checksums["files"]}
        for relative in ("base/dl_fft2r_fc32_ansi.c", "base/dl_fft4r_fc32_ansi.c"):
            source = directory / relative
            data = source.read_bytes()
            entry = expected[relative]
            if len(data) != entry["size"] or sha(data) != entry["hash"]:
                raise ValueError(f"Resolved source notice checksum differs: {source}")
            lines = []
            for line in data.splitlines(keepends=True):
                if not line.startswith(b"//"):
                    break
                lines.append(line)
            if not lines or b"Copyright" not in lines[0]:
                raise ValueError(f"No leading source notice: {source}")
            source_name = (f"$COMPONENT_SOURCE/espressif__dl_fft/{relative}"
                           if fft_name in overrides else None)
            add(source, Path("managed/espressif__dl_fft/source-notices") / (relative + ".txt"),
                source_name=source_name, kind="verbatim leading line comments", content=b"".join(lines))

    # Retain notices already supplied with local adaptations and references.
    retained = [
        "firmware/components/espocket_settings/license.txt",
        "firmware/components/espocket_imu/upstream/license.txt",
        "firmware/components/espocket_system/resources/fonts/OFL.txt",
        "firmware/native_apps/badge/upstream/LICENSE", "firmware/native_apps/badge/upstream/NOTICE",
        "firmware/native_apps/bubble_wrap/LICENSE", "firmware/native_apps/brick_breaker/LICENSE",
        "firmware/native_apps/pinball/LICENSE", "firmware/native_apps/water/LICENSE",
        "firmware/native_apps/solar_system/LICENSE", "firmware/native_apps/solar_system/NOTICE",
        "scripts/firmware/watchfaces/upstream/LICENSE",
    ]
    for relative in retained:
        add(ROOT / relative, Path("local") / relative)

    # SDK notice files: do not imply all SDK components are linked into firmware.
    add(idf / "LICENSE", Path("esp-idf/LICENSE"), source_name="$IDF_PATH/LICENSE")
    for source in legal_files(idf / "components"):
        relative = source.relative_to(idf)
        add(source, Path("esp-idf") / text_name(relative), source_name="$IDF_PATH/" + relative.as_posix())

    # Build-time npm dependencies are separate from the firmware components.
    npm_lock = json.loads((npm_base / "package-lock.json").read_text())
    for relative, locked_package in sorted(npm_lock["packages"].items()):
        if not relative:
            continue
        directory = npm_base / relative
        package_json = directory / "package.json"
        if not package_json.is_file():
            npm_packages.append({"lock_path": relative, "version": locked_package.get("version"),
                                 "declared_license": locked_package.get("license"), "status": "not installed", "documents": []})
            continue
        package = json.loads(package_json.read_text())
        if package.get("version") != locked_package.get("version"):
            raise ValueError(f"Installed npm package version differs from lock: {relative}")
        paths = []
        for source in legal_files(directory):
            # A nested package has its own lock entry and notices.
            rel = source.relative_to(directory)
            if "node_modules" in rel.parts:
                continue
            dest = Path("npm") / package["name"] / package["version"] / text_name(rel)
            add(source, dest)
            paths.append(dest.as_posix())
        npm_packages.append({"name": package["name"], "version": package["version"], "lock_path": relative,
                             "declared_license": package.get("license", locked_package.get("license")),
                             "repository": package.get("repository"), "author": package.get("author"),
                             "integrity": locked_package.get("integrity"), "documents": paths,
                             "status": "supplied documents copied" if paths else "license declared; no supplied license document"})

    # Some build-tool packages declare Apache-2.0 without shipping its text.
    # Supply the standard text separately; never invent a package copyright.
    add(managed / "espressif__brookesia_system_core/license.txt", Path("standard/Apache-2.0.txt"))
    for item in npm_packages:
        if item.get("declared_license") == "Apache-2.0":
            item["declared_license_text"] = "standard/Apache-2.0.txt"

    # Keep key font notices easy to find without searching the full LVGL tree.
    font_base = managed / "lvgl__lvgl/scripts/built_in_font/font_license"
    for folder, name in [("Montserrat", "OFL.txt"), ("SourceHanSansSC", "LICENSE.txt"),
                         ("FontAwesome5", "LICENSE.txt")]:
        add(font_base / folder / name, Path("fonts") / folder / name)

    # Preserve the exact conflicting Nofrendo header and the QuickJS port notice.
    for component, relative, filename in [
        ("espressif__brookesia_emulation_nes", "src/nofrendo/nes/nes.c", "Nofrendo-source-header.txt"),
        ("espressif__quickjs-ng", "port/stub.c", "QuickJS-port-source-header.txt"),
        ("espressif__freetype", "freetype/include/freetype/freetype.h", "FreeType-source-header.txt"),
    ]:
        source = managed / component / relative
        add(source, Path("headers") / filename, kind="verbatim leading comment", content=leading_comment(source))

    # FreeType explicitly points to embedded contributions with separate terms.
    freetype = managed / "espressif__freetype/freetype"
    for relative in ["src/bdf/README", "src/pcf/README"]:
        source = freetype / relative
        add(source, Path("managed/espressif__freetype/freetype") / (relative + ".txt"))
    for relative, count in [
        ("src/gzip/zlib.h", 1), ("src/autofit/ft-hb-ft.c", 1),
        ("src/autofit/ft-hb-decls.h", 1), ("src/autofit/ft-hb-types.h", 1),
        ("src/autofit/hb-script-list.h", 1), ("src/base/fthash.c", 2),
        ("include/freetype/internal/fthash.h", 2),
    ]:
        source = freetype / relative
        add(source, Path("headers/FreeType") / (relative + ".txt"),
            kind="verbatim leading comments", content=leading_comment(source, count))

    # Canonical texts were fetched once from their publishers; regeneration is offline.
    canonical = json.loads((DEST / "standard/sources.json").read_text())
    for item in canonical:
        source = DEST / "standard" / item["file"]
        if sha(source.read_bytes()) != item["sha256"]:
            raise ValueError(f"Canonical license text changed: {source}")
        add(source, Path("standard") / item["file"], source_name=item["url"])

    try:
        idf_revision = subprocess.check_output(["git", "-C", str(idf), "describe", "--always", "--dirty"], text=True).strip()
    except subprocess.CalledProcessError:
        idf_revision = "unknown"
    for component in components:
        prefix = "managed/" + component["name"].replace("/", "__", 1) + "/"
        component["documents"] = [d["file"] for d in documents if d["file"].startswith(prefix)]
    manifest = {"schema": 1, "scope": "supplied legal documents, including optional and build-only dependencies; not a binary clearance report",
                "inputs": {p: sha((ROOT / p).read_bytes()) for p in
                           ["firmware/dependencies.lock", SUPPLEMENTAL_LOCK, COLLECTION_IDENTITIES, "firmware/store-app-dependencies.json", "firmware/runtime_apps/hello/package-lock.json", SOURCE_REFERENCES]},
                "idf_revision": idf_revision, "components": components, "npm_packages": npm_packages,
                "locked_components_not_materialized": sorted(k for k in locked if k not in {"brookesia_hal_custom", "idf"} and k not in sources),
                "documents": sorted(documents, key=lambda d: d["file"])}
    (DEST / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    for retired in sorted(previous_files - {d["file"] for d in documents}):
        # Remove only previously inventoried generated copies, not hand-written guides.
        target = DEST / retired
        if target.is_file():
            target.unlink()

    index = ["# Collected license and notice texts", "", "[License guide](README.md) · [Third-party notices](../THIRD_PARTY_NOTICES.md) · [Source and SHA-256 inventory](manifest.json)", "",
             "These are copies of supplied documents, including optional components and build tools. A copied license does not establish that its component is linked, or that unrelated artwork is licensed.", "",
             "## Firmware components", "", "| Materialized component | Locked version | Declared license | Supplied documents |", "| --- | --- | --- | --- |"]
    for item in components:
        docs = ", ".join(f"[{Path(p).name}]({p})" for p in item["documents"])
        index.append(f"| `{item['name']}` | {item.get('version', 'not in current lock')} | {item.get('declared_license') or 'see supplied texts / headers'} | {docs or 'see nested source headers'} |")
    index += ["", "## Build-time npm packages", "", "A declaration without a supplied document is recorded as such; it is not rewritten into a new grant.", "",
              "| Package | Version | Declared license | Supplied documents / status |", "| --- | --- | --- | --- |"]
    for item in npm_packages:
        docs = ", ".join(f"[{Path(p).name}]({p})" for p in item["documents"])
        if not docs and item.get("declared_license_text"):
            docs = f"{item['status']}; [standard license text]({item['declared_license_text']})"
        index.append(f"| `{item.get('name', item['lock_path'])}` | {item['version']} | {item.get('declared_license') or 'not declared'} | {docs or item['status']} |")
    for title, prefix in [("SDK texts", "esp-idf/"), ("Local adaptations and references", "local/"),
                          ("Font texts", "fonts/"), ("Source-header notices", "headers/"), ("Canonical license texts", "standard/")]:
        index += ["", "## " + title, ""]
        index.extend(f"- [{item['file']}]({item['file']})" for item in manifest["documents"] if item["file"].startswith(prefix))
    (DEST / "INDEX.md").write_text("\n".join(index) + "\n")
    print(f"Collected {len(documents)} documents, {len(components)} materialized components, {len(npm_packages)} locked npm packages")


if __name__ == "__main__":
    main()
