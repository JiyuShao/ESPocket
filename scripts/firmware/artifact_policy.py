"""Fail-closed policy for public/private staging and artifact handoff."""
import json
from pathlib import Path


PUBLIC_PROFILES = frozenset({"standalone", "public"})
PRIVATE_PROFILES = frozenset({"private"})
PUBLIC_HANDOFFS = frozenset({"upload", "catalog", "bpk", "release", "screenshot"})


def extension_metadata(manifest):
    value = manifest.get("extensions")
    if not isinstance(value, dict):
        raise ValueError("candidate extensions metadata is required")
    profile = value.get("profile")
    count = value.get("count")
    redistributable = value.get("redistributable")
    if profile not in PUBLIC_PROFILES | PRIVATE_PROFILES:
        raise ValueError("candidate extension profile is not allowlisted")
    if type(count) is not int or count < 0:
        raise ValueError("candidate extension count is invalid")
    if type(redistributable) is not bool:
        raise ValueError("candidate redistributable flag is required")
    if profile in PUBLIC_PROFILES and (count != 0 or not redistributable):
        raise ValueError("public candidate extension metadata is not allowlisted")
    if profile in PRIVATE_PROFILES and (count == 0 or redistributable):
        raise ValueError("private candidate extension metadata is not allowlisted")
    return value


def assert_private_candidate(manifest):
    """Allow private material only in an explicitly private staging path."""
    extensions = extension_metadata(manifest)
    if extensions["profile"] not in PRIVATE_PROFILES:
        raise ValueError("private staging requires the private profile")
    return True


def assert_public_candidate(manifest, handoff):
    """Reject private candidates at every public artifact boundary."""
    if handoff not in PUBLIC_HANDOFFS:
        raise ValueError(f"unknown public artifact handoff: {handoff}")
    extensions = extension_metadata(manifest)
    if extensions["profile"] not in PUBLIC_PROFILES:
        raise ValueError(f"redistributable:false candidate is blocked from {handoff}")
    return True


def assert_public_candidate_file(path, handoff):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("candidate manifest is missing or unsafe")
    return assert_public_candidate(json.loads(path.read_text()), handoff)


def assert_source_redistributable(source, handoff):
    """Require an explicit redistribution decision and source-local rights records."""
    source = Path(source).resolve()
    manifest_path = source / "manifest.json"
    if not manifest_path.is_file() or manifest_path.is_symlink():
        raise ValueError("source manifest is required for public artifact handoff")
    manifest = json.loads(manifest_path.read_text())
    package = manifest.get("package", {}) if isinstance(manifest, dict) else {}
    if (not isinstance(package, dict) or not isinstance(manifest, dict) or
            manifest.get("redistributable") is not True or package.get("redistributable", True) is not True):
        raise ValueError(f"Explicit redistributable:true is required; source is blocked from {handoff}: {source}")
    for field in ("provenance", "license"):
        name = manifest.get(field)
        if (not isinstance(name, str) or not name or Path(name).name != name or name in {"..", "manifest.json"}):
            raise ValueError(f"Source-local {field} evidence is required for {handoff}: {source}")
        path = source / name
        if not path.is_file() or path.is_symlink() or not path.read_text().strip():
            raise ValueError(f"Invalid source {field} evidence for {handoff}: {path}")
    if manifest["license"] == manifest["provenance"]:
        raise ValueError(f"Source requires distinct license and provenance evidence for {handoff}: {source}")
    return manifest


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("handoff", choices=("bpk", "release", "staging"))
    args = parser.parse_args()
    assert_source_redistributable(args.source, args.handoff)
