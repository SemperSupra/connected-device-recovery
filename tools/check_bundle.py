"""Check a previously pinned, stored ZIP bundle without extracting its files."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import zipfile

CHUNK = 1024 * 1024
MAX_FILES = 4096
MAX_BYTES = 2 * 1024**3


class Rejected(ValueError):
    pass


def require(ok, reason):
    if not ok:
        raise Rejected(reason)


def digest(stream, size):
    h = hashlib.sha256()
    remaining = size
    while remaining:
        block = stream.read(min(CHUNK, remaining))
        require(block, "short_read")
        h.update(block)
        remaining -= len(block)
    require(not stream.read(1), "long_read")
    return h.hexdigest()


def check(path, expected):
    require(type(expected) is dict and set(expected) == {"bytes", "bundle_sha256", "member_sha256"},
            "invalid_descriptor")
    size = expected["bytes"]
    require(type(size) is int and 0 < size <= MAX_BYTES, "invalid_size")
    for key in ("bundle_sha256", "member_sha256"):
        require(isinstance(expected[key], str) and re.fullmatch("[0-9a-f]{64}", expected[key]),
                "invalid_digest")
    require(path.is_file() and not path.is_symlink(), "invalid_file")
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        require(before.st_size == size, "size_mismatch")
        require(digest(stream, size) == expected["bundle_sha256"], "bundle_mismatch")
        stream.seek(0)
        matches = 0
        total = 0
        names = set()
        with zipfile.ZipFile(stream) as archive:
            require(0 < len(archive.filelist) <= MAX_FILES, "member_count")
            for info in archive.infolist():
                name = info.filename
                require(name == info.orig_filename and not set(name).intersection("\\:")
                        and all(part not in ("", ".", "..") for part in name.split("/")),
                        "invalid_member")
                require(name.casefold() not in names, "duplicate_name")
                names.add(name.casefold())
                require(stat.S_IFMT(info.external_attr >> 16) in (0, stat.S_IFREG)
                        and not info.flag_bits & 1 and not info.is_dir(), "unsupported_member")
                require(info.compress_type == zipfile.ZIP_STORED
                        and info.compress_size == info.file_size, "unsupported_compression")
                total += info.file_size
                require(total <= size, "invalid_total")
                with archive.open(info) as member:
                    observed = digest(member, info.file_size)
                if observed == expected["member_sha256"]:
                    require(info.file_size > 0, "empty_target")
                    matches += 1
        after = os.fstat(stream.fileno())
        require((before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns),
                "input_changed")
    require(matches == 1, "member_absent" if matches == 0 else "ambiguous_member")
    return {"schema": "bundle-check/v1", "result": "MATCH", "members": len(names),
            "bytes_checked": size, "matched_members": matches, "extracted_files": 0,
            "execution_authority": "NONE"}


def unique(pairs):
    result = dict(pairs)
    require(len(pairs) == len(result), "duplicate_field")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("descriptor", type=Path)
    args = parser.parse_args()
    try:
        with args.descriptor.open("rb") as source:
            raw = source.read(4097)
        require(len(raw) <= 4096, "descriptor_too_large")
        result = check(args.bundle, json.loads(raw, object_pairs_hook=unique))
    except Rejected as exc:
        result = {"result": "REJECTED", "reason": str(exc)}
    except (OSError, ValueError, RecursionError, RuntimeError, EOFError, zipfile.BadZipFile):
        result = {"result": "REJECTED", "reason": "unreadable_input"}
    print(json.dumps(result, sort_keys=True))
    return 0 if result["result"] == "MATCH" else 1


if __name__ == "__main__":
    sys.exit(main())
