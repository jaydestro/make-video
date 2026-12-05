#!/usr/bin/env python3
"""Helpers for local media snapshots and safe ASS text and filenames."""

import argparse
from contextlib import ExitStack
import errno
from functools import lru_cache
import json
import os
from pathlib import Path, PureWindowsPath
import re
import shutil
import stat
import subprocess
import sys


def _relative_media_path(value):
    value = os.fspath(value)
    if not isinstance(value, str):
        raise TypeError("Media paths must be text paths")
    windows_path = PureWindowsPath(value)
    if (not value or "\0" in value or windows_path.drive or windows_path.root
            or ".." in re.split(r"[/\\]", value)
            or (os.name == "nt" and ":" in value)):
        raise ValueError("Media paths must be relative and cannot traverse or name a drive")
    path = Path(value)
    if not path.parts or value.endswith((os.sep, os.altsep or os.sep)):
        raise ValueError("Media paths must name a file")
    return path


def _media_root(value):
    value = os.fspath(value)
    if not isinstance(value, str):
        raise TypeError("Media roots must be text paths")
    root = Path(value)
    if not root.is_absolute() or ".." in root.parts:
        raise ValueError("Media roots must be absolute, existing directories without traversal")
    return root


def _posix_parent(root, parts, create, stack):
    if (not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY")
            or not hasattr(os, "O_NONBLOCK")
            or os.open not in os.supports_dir_fd or os.mkdir not in os.supports_dir_fd):
        raise NotImplementedError("Safe media staging needs directory-relative no-follow opens")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    parent = os.open(root.anchor, flags)
    stack.callback(os.close, parent)
    for part, may_create in [*((p, False) for p in root.parts[1:]),
                             *((p, create) for p in parts)]:
        try:
            child = os.open(part, flags, dir_fd=parent)
        except FileNotFoundError:
            if not may_create:
                raise
            try:
                os.mkdir(part, 0o700, dir_fd=parent)
            except FileExistsError:
                pass
            child = os.open(part, flags, dir_fd=parent)
        stack.callback(os.close, child)
        parent = child
    return parent


@lru_cache(maxsize=1)
def _windows_api():
    import ctypes
    from ctypes import wintypes

    class AttributeTagInfo(ctypes.Structure):
        _fields_ = [("attributes", wintypes.DWORD), ("tag", wintypes.DWORD)]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                   wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD,
                                   wintypes.HANDLE]
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.GetFileInformationByHandleEx.argtypes = [wintypes.HANDLE, ctypes.c_int,
                                                    wintypes.LPVOID, wintypes.DWORD]
    kernel.GetFileInformationByHandleEx.restype = wintypes.BOOL
    kernel.GetFileType.argtypes = [wintypes.HANDLE]
    kernel.GetFileType.restype = wintypes.DWORD
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel.CloseHandle.restype = wintypes.BOOL
    return kernel, AttributeTagInfo


def _windows_handle(path, *, directory=False, create=False):
    import ctypes

    read_attributes, generic_read, generic_write = 0x80, 0x80000000, 0x40000000
    share_read, share_write = 0x1, 0x2
    open_reparse_point, backup_semantics = 0x00200000, 0x02000000
    normal_attribute, directory_attribute, reparse_attribute = 0x80, 0x10, 0x400
    create_new, open_existing, attribute_tag_info, disk_file = 1, 3, 9, 1
    kernel, info_type = _windows_api()
    access = read_attributes if directory else (generic_write if create else generic_read)
    # Deny delete sharing to pin directories; opened files also deny write sharing.
    share = share_read | (share_write if directory else 0)
    flags = open_reparse_point | (backup_semantics if directory else normal_attribute)
    disposition = create_new if create else open_existing
    handle = kernel.CreateFileW(str(path), access, share, None, disposition, flags, None)
    if handle == ctypes.c_void_p(-1).value:
        error = ctypes.get_last_error()
        if create and error in (80, 183):
            raise FileExistsError(errno.EEXIST, "Snapshot file already exists", str(path))
        raise ctypes.WinError(error)
    try:
        info = info_type()
        if not kernel.GetFileInformationByHandleEx(handle, attribute_tag_info, ctypes.byref(info),
                                                   ctypes.sizeof(info)):
            raise ctypes.WinError(ctypes.get_last_error())
        if info.attributes & reparse_attribute:
            raise OSError(errno.ELOOP, "Reparse points are not allowed", str(path))
        if (bool(info.attributes & directory_attribute) != directory
                or kernel.GetFileType(handle) != disk_file):
            raise OSError(errno.EINVAL, "Expected a regular file or directory", str(path))
        return handle
    except BaseException:
        kernel.CloseHandle(handle)
        raise


def _windows_parent(root, parts, create, stack):
    kernel, _ = _windows_api()
    current = Path(root.anchor)
    stack.callback(kernel.CloseHandle, _windows_handle(current, directory=True))
    for part, may_create in [*((p, False) for p in root.parts[1:]),
                             *((p, create) for p in parts)]:
        current /= part
        if may_create:
            try:
                os.mkdir(current, 0o700)
            except FileExistsError:
                pass
        stack.callback(kernel.CloseHandle, _windows_handle(current, directory=True))
    return current


def _windows_file(path, create, stack):
    import msvcrt

    handle = _windows_handle(path, create=create)
    try:
        fd = msvcrt.open_osfhandle(handle, os.O_BINARY | (os.O_WRONLY if create else os.O_RDONLY))
    except BaseException:
        _windows_api()[0].CloseHandle(handle)
        raise
    return _fd_file(fd, "wb" if create else "rb", stack)


def _fd_file(fd, mode, stack):
    try:
        file = os.fdopen(fd, mode)
    except BaseException:
        os.close(fd)
        raise
    return stack.enter_context(file)


def _require_regular_file(info, path):
    if not stat.S_ISREG(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
        raise OSError(errno.EINVAL, "Dropped media must be a regular file", str(path))


def stage_media(drop_root, relative_path, snapshot_root, destination_relative_path=None):
    """Exclusively copy a regular dropped file into an existing snapshot root.

    Both roots must be absolute, existing directories. Relative paths cannot use
    traversal, drives, or links. Callers must protect the roots and their parents
    against concurrent replacement, including through rendering; this is not a
    filesystem or decoder sandbox. A failed copy can leave a partial new file.
    """
    drop_root = _media_root(drop_root)
    snapshot_root = _media_root(snapshot_root)
    source_path = _relative_media_path(relative_path)
    destination_path = _relative_media_path(
        source_path if destination_relative_path is None else destination_relative_path)
    with ExitStack() as stack:
        if os.name == "nt":
            source_parent = _windows_parent(drop_root, source_path.parts[:-1], False, stack)
            source_name = source_parent / source_path.name
            inspected = os.lstat(source_name)
            _require_regular_file(inspected, source_name)
            source = _windows_file(source_name, False, stack)
        elif os.name == "posix":
            source_parent = _posix_parent(drop_root, source_path.parts[:-1], False, stack)
            inspected = os.stat(source_path.name, dir_fd=source_parent, follow_symlinks=False)
            _require_regular_file(inspected, source_path)
            flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
            fd = os.open(source_path.name, flags, dir_fd=source_parent)
            source = _fd_file(fd, "rb", stack)
        else:
            raise NotImplementedError("Safe media staging is unsupported on this platform")

        before = os.fstat(source.fileno())
        _require_regular_file(before, source_path)
        if (before.st_dev, before.st_ino) != (inspected.st_dev, inspected.st_ino):
            raise OSError("Dropped media changed while it was being opened")

        if os.name == "nt":
            destination_parent = _windows_parent(
                snapshot_root, destination_path.parts[:-1], True, stack)
            destination = _windows_file(destination_parent / destination_path.name, True, stack)
        else:
            destination_parent = _posix_parent(
                snapshot_root, destination_path.parts[:-1], True, stack)
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
            fd = os.open(destination_path.name, flags, 0o600, dir_fd=destination_parent)
            destination = _fd_file(fd, "wb", stack)
        shutil.copyfileobj(source, destination, length=1024 * 1024)
        destination.flush()
        after = os.fstat(source.fileno())
        if (before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
                after.st_size, after.st_mtime_ns, after.st_ctime_ns):
            raise OSError("Dropped media changed while it was being staged")
    return snapshot_root / destination_path


class MediaNormalizationError(Exception):
    pass


def _snapshot_input(snapshot_root, relative_path, stack):
    if os.name == "nt":
        parent = _windows_parent(snapshot_root, relative_path.parts[:-1], False, stack)
        path = parent / relative_path.name
        inspected = os.lstat(path)
        _require_regular_file(inspected, path)
        source = _windows_file(path, False, stack)
    elif os.name == "posix":
        parent = _posix_parent(snapshot_root, relative_path.parts[:-1], False, stack)
        inspected = os.stat(relative_path.name, dir_fd=parent, follow_symlinks=False)
        _require_regular_file(inspected, relative_path)
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        fd = os.open(relative_path.name, flags, dir_fd=parent)
        source = _fd_file(fd, "rb", stack)
    else:
        raise NotImplementedError("Safe media normalization is unsupported on this platform")
    before = os.fstat(source.fileno())
    _require_regular_file(before, relative_path)
    if (before.st_dev, before.st_ino) != (inspected.st_dev, inspected.st_ino):
        raise OSError("Snapshot media changed while it was being opened")
    return source, before


def _probe_pipe(file, ffprobe):
    file.seek(0)
    command = [
        ffprobe, "-v", "error", "-protocol_whitelist", "pipe",
        "-show_streams", "-show_entries", "stream=codec_type,codec_name,nb_frames:stream_disposition=attached_pic",
        "-of", "json", "-i", "pipe:0",
    ]
    result = subprocess.run(command, stdin=file, capture_output=True, check=False)
    if result.returncode:
        raise MediaNormalizationError("The selected media could not be inspected without external references.")
    try:
        streams = json.loads(result.stdout).get("streams")
    except (AttributeError, UnicodeError, json.JSONDecodeError):
        raise MediaNormalizationError("The selected media returned invalid inspection metadata.") from None
    if not isinstance(streams, list) or not streams:
        raise MediaNormalizationError("The selected media has no usable streams.")
    return streams


def _normalization_profile(streams):
    video = [stream for stream in streams
             if isinstance(stream, dict) and stream.get("codec_type") == "video"
             and stream.get("disposition", {}).get("attached_pic") != 1]
    audio = [stream for stream in streams
             if isinstance(stream, dict) and stream.get("codec_type") == "audio"]
    image_codecs = {"apng", "bmp", "dpx", "exr", "jpeg2000", "jpegls", "mjpeg",
                    "pam", "pbm", "pcx", "pgm", "pgmyuv", "png", "ppm",
                    "sgi", "sunrast", "svg", "targa", "tiff", "webp", "xbm", "xwd"}
    if video and not audio and len(video) == 1:
        frames = video[0].get("nb_frames")
        if (frames == "1" or frames == 1
                or (frames in (None, "N/A") and video[0].get("codec_name") in image_codecs)):
            return "image", ".png"
    if video:
        return "video", ".mkv"
    if audio:
        return "audio", ".wav"
    raise MediaNormalizationError("The selected media must contain usable image, video, or audio data.")


def normalize_media(snapshot_root, relative_path, normalized_root, destination_stem,
                    ffmpeg="ffmpeg", ffprobe="ffprobe"):
    """Create a self-contained render input by decoding or remuxing from stdin.

    The original snapshot is not passed to FFmpeg by filename. Only the pipe
    protocol is available, so embedded playlists and media references cannot
    open local files or network resources. The normalized output is new and
    never replaces an existing file.
    """
    snapshot_root = _media_root(snapshot_root)
    normalized_root = _media_root(normalized_root)
    source_path = _relative_media_path(relative_path)
    destination_stem = _relative_media_path(destination_stem)
    with ExitStack() as stack:
        source, before = _snapshot_input(snapshot_root, source_path, stack)
        streams = _probe_pipe(source, ffprobe)
        kind, extension = _normalization_profile(streams)
        destination_path = destination_stem.with_suffix(extension)
        if destination_path.name == destination_stem.name and extension:
            destination_path = destination_path.parent / (destination_path.name + extension)
        if os.name == "nt":
            destination_parent = _windows_parent(
                normalized_root, destination_path.parts[:-1], True, stack)
            reserved = destination_parent / destination_path.name
            with _windows_file(reserved, True, stack):
                pass
        else:
            destination_parent = _posix_parent(
                normalized_root, destination_path.parts[:-1], True, stack)
            reserved = normalized_root / destination_path
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
            fd = os.open(destination_path.name, flags, 0o600, dir_fd=destination_parent)
            with _fd_file(fd, "wb", stack):
                pass
        if kind == "video":
            conversion = ["-map", "0:v:0", "-map", "0:a:0?", "-c", "copy", "-f", "matroska"]
        elif kind == "audio":
            conversion = ["-map", "0:a:0", "-vn", "-sn", "-dn", "-c:a", "pcm_s16le", "-f", "wav"]
        else:
            conversion = ["-map", "0:v:0", "-frames:v", "1", "-an", "-sn", "-dn", "-c:v", "png", "-f", "image2"]
        source.seek(0)
        result = subprocess.run([
            ffmpeg, "-nostdin", "-hide_banner", "-v", "error", "-y",
            "-protocol_whitelist", "pipe", "-i", "pipe:0",
            "-map_metadata", "-1", "-map_chapters", "-1", *conversion, str(reserved),
        ], stdin=source, capture_output=True, check=False)
        if result.returncode:
            try:
                reserved.unlink()
            except OSError:
                pass
            raise MediaNormalizationError("The selected media could not be normalized safely.") from None
        after = os.fstat(source.fileno())
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            try:
                reserved.unlink()
            except OSError:
                pass
            raise OSError("Snapshot media changed while it was being normalized")
        try:
            with reserved.open("rb") as normalized:
                _probe_pipe(normalized, ffprobe)
        except BaseException:
            try:
                reserved.unlink()
            except OSError:
                pass
            raise
    return reserved


def escape_ass_text(text):
    """Encode plain text for an ASS event, not for an override block."""
    # A word joiner prevents a literal backslash from starting an ASS escape.
    text = text.replace("\\", "\\\u2060").replace("{", r"\{").replace("}", r"\}")
    return text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", r"\N")


def ass_filter_path(filename):
    """Build an ASS filter for a generated, simple local filename only."""
    if not isinstance(filename, str) or not re.fullmatch(
            r"[A-Za-z0-9_][A-Za-z0-9_-]*\.ass", filename, flags=re.ASCII):
        raise ValueError("ASS filename must be a simple generated local .ass basename")
    return f"ass=filename={filename}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path, help="UTF-8 JSON boundary corpus")
    args = parser.parse_args()
    corpus = json.loads(args.corpus.read_text(encoding="utf-8"))
    result = {
        "escaped": [escape_ass_text(case["input"]) for case in corpus["texts"]],
        "ass_filters": {name: ass_filter_path(name) for name in corpus["safe_ass_filenames"]},
    }
    sys.stdout.buffer.write(json.dumps(result, ensure_ascii=False).encode("utf-8") + b"\n")


if __name__ == "__main__":
    main()
