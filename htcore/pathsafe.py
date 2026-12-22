"""Safe filesystem helpers: atomic writes, path containment, upload limits, zip extraction.

Everything here is standard library only. The rules are deliberately strict because the
local HTTP API accepts paths and archives from the browser:

* writes are atomic (temp file in the same folder + os.replace)
* every path we create or read on behalf of a request must stay under an allowed root
* archives are extracted with entry-count, per-file and total-size limits
* symlinks and absolute/`..` entries inside archives are refused
"""
import os
import shutil
import tempfile
import time
import zipfile
from pathlib import Path

MAX_FILE_BYTES = 64 * 1024 * 1024          # single text/asset file read limit
MAX_UPLOAD_BYTES = 32 * 1024 * 1024         # one browser upload (base64 decoded)
MAX_ARCHIVE_ENTRIES = 50000
MAX_ARCHIVE_FILE_BYTES = 256 * 1024 * 1024
MAX_ARCHIVE_TOTAL_BYTES = 2 * 1024 * 1024 * 1024
BINARY_SNIFF_BYTES = 8192


class UnsafePath(ValueError):
    pass


def atomic_write_bytes(path, data):
    """Write `data` to `path` atomically; returns the Path."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".ht-", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return path


def atomic_write_text(path, text, encoding="utf-8"):
    return atomic_write_bytes(path, text.encode(encoding))


def backup_file(path, backup_dir, suffix=None):
    """Copy an existing file into backup_dir before it is overwritten. Returns Path or None."""
    src = Path(path)
    if not src.is_file():
        return None
    dest_dir = Path(backup_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    name = "%s.%s%s%s" % (src.stem, stamp, suffix or "", src.suffix)
    dest = dest_dir / name
    n = 1
    while dest.exists():
        dest = dest_dir / ("%s.%s-%d%s" % (src.stem, stamp, n, src.suffix))
        n += 1
    shutil.copy2(src, dest)
    return dest


def resolve_existing(path):
    """Resolve a user supplied path (symlinks resolved) and refuse non-regular files."""
    p = Path(str(path).strip().strip('"')).expanduser()
    try:
        rp = p.resolve(strict=True)
    except (OSError, RuntimeError) as e:
        raise UnsafePath("path not accessible: %s" % e)
    if not (rp.is_file() or rp.is_dir()):
        raise UnsafePath("not a regular file or folder: %s" % rp)
    return rp


def is_within(path, roots):
    """True when `path` is inside one of `roots` (both resolved, case-insensitive on Windows)."""
    rp = Path(path).resolve()
    for root in roots:
        try:
            rr = Path(root).resolve()
        except OSError:
            continue
        try:
            rp.relative_to(rr)
            return True
        except ValueError:
            continue
    return False


def safe_join(root, *parts):
    """Join under root and refuse escaping it."""
    root = Path(root)
    target = root.joinpath(*[str(p) for p in parts])
    try:
        resolved = target.resolve()
        resolved.relative_to(root.resolve())
    except (ValueError, OSError):
        raise UnsafePath("path escapes the project folder")
    return resolved


def safe_upload_name(name, fallback="upload.bin"):
    base = Path(str(name or fallback).replace("\\", "/")).name
    base = "".join(c for c in base if c.isprintable() and c not in '<>:"|?*')
    return base or fallback


def looks_binary(data, sniff=None):
    """Heuristic: NUL bytes in the first few KB mean binary."""
    head = data[:sniff or BINARY_SNIFF_BYTES]
    if not head:
        return False
    if b"\x00" in head:
        return True
    text = sum(1 for b in head if b in (9, 10, 13) or 32 <= b < 127 or b >= 128)
    return text / len(head) < 0.85


def read_limited(path, limit=MAX_FILE_BYTES):
    p = Path(path)
    size = p.stat().st_size
    if size > limit:
        raise UnsafePath("file is too large to open here (%d MB, limit %d MB)" % (size // 1048576, limit // 1048576))
    return p.read_bytes()


def _zip_entry_name(info):
    name = info.filename
    if not name or name.endswith("/"):
        return None
    norm = name.replace("\\", "/")
    if norm.startswith("/") or norm.startswith("../") or "/../" in norm or norm == "..":
        raise UnsafePath("archive contains an unsafe path: %s" % name)
    if len(norm) > 1 and norm[1] == ":":
        raise UnsafePath("archive contains an absolute path: %s" % name)
    return norm


def zip_entries(path, max_entries=MAX_ARCHIVE_ENTRIES):
    """List regular file entries of a zip with basic sanity checks. Never extracts."""
    with zipfile.ZipFile(path) as zf:
        infos = zf.infolist()
        if len(infos) > max_entries:
            raise UnsafePath("archive has too many entries (%d)" % len(infos))
        out = []
        for info in infos:
            name = _zip_entry_name(info)
            if name is None:
                continue
            mode = (info.external_attr >> 16) & 0o170000
            if mode == 0o120000:
                raise UnsafePath("archive contains a symbolic link: %s" % info.filename)
            out.append({"name": name, "size": info.file_size, "compressed": info.compress_size})
        return out


def safe_extract_zip(path, dest, max_entries=MAX_ARCHIVE_ENTRIES,
                     max_file=MAX_ARCHIVE_FILE_BYTES, max_total=MAX_ARCHIVE_TOTAL_BYTES):
    """Extract a zip under `dest` with path and size guards. Returns the list of files written."""
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    written, total = [], 0
    with zipfile.ZipFile(path) as zf:
        infos = zf.infolist()
        if len(infos) > max_entries:
            raise UnsafePath("archive has too many entries (%d)" % len(infos))
        for info in infos:
            name = _zip_entry_name(info)
            if name is None:
                continue
            if info.file_size > max_file:
                raise UnsafePath("archive entry too large: %s" % name)
            total += info.file_size
            if total > max_total:
                raise UnsafePath("archive expands beyond the allowed total size")
            target = safe_join(dest, *name.split("/"))
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, open(target, "wb") as fh:
                shutil.copyfileobj(src, fh, 1024 * 1024)
            written.append(target)
    return written
