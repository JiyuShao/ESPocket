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
    """Reject a source manifest explicitly marked as private."""
    source = Path(source)
    manifest_path = source / "manifest.json"
    if not manifest_path.is_file() or manifest_path.is_symlink():
        raise ValueError("source manifest is required for public artifact handoff")
    manifest = json.loads(manifest_path.read_text())
    package = manifest.get("package", manifest)
    if package.get("redistributable") is False or manifest.get("redistributable") is False:
        raise ValueError(f"redistributable:false source is blocked from {handoff}")
    return manifest
