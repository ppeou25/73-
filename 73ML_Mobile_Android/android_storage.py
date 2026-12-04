"""Small, testable bridge for Android Storage Access Framework streams.

The Java resolver/stream objects are supplied by python-for-android at runtime.
Keeping byte transfer here makes import/export behavior testable without a device.
"""
from pathlib import Path
import os


def read_uri_bytes(resolver, uri, jarray_factory, chunk_size=65536):
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    stream = resolver.openInputStream(uri)
    if stream is None:
        raise OSError("无法读取所选文件，请检查文件权限或重新选择")
    chunks = []
    try:
        buffer = jarray_factory("b")([0] * chunk_size)
        while True:
            count = int(stream.read(buffer))
            if count < 0:
                break
            if count == 0:
                continue
            if count > chunk_size:
                raise OSError("Android 文件流返回了无效的读取长度")
            chunks.append(bytes((int(buffer[i]) & 0xFF) for i in range(count)))
    finally:
        stream.close()
    return b"".join(chunks)


def write_uri_bytes(resolver, uri, raw, jarray_factory, chunk_size=65536):
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    data = bytes(raw)
    stream = resolver.openOutputStream(uri)
    if stream is None:
        raise OSError("无法写入目标文件，请重新选择保存位置")
    written = 0
    try:
        for offset in range(0, len(data), chunk_size):
            chunk = data[offset:offset + chunk_size]
            signed = [value if value < 128 else value - 256 for value in chunk]
            array = jarray_factory("b")(signed)
            stream.write(array, 0, len(signed))
            written += len(chunk)
        stream.flush()
    finally:
        stream.close()
    return written


def atomic_write_bytes(path, raw):
    """Replace a local cache file only after all bytes have been written."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".tmp")
    try:
        with temporary.open("wb") as handle:
            handle.write(bytes(raw))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(str(temporary), str(target))
    except Exception:
        try:
            temporary.unlink()
        except OSError:
            pass
        raise
    return target
