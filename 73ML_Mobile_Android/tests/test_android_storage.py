import ast
import sys
from pathlib import Path

ROOT = str(Path(__file__).resolve().parents[1])
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import android_storage


class FakeInputStream:
    def __init__(self, data):
        self.data = bytes(data)
        self.offset = 0
        self.closed = False

    def read(self, target):
        if self.offset >= len(self.data):
            return -1
        count = min(len(target), len(self.data) - self.offset)
        for index, value in enumerate(self.data[self.offset:self.offset + count]):
            target[index] = value if value < 128 else value - 256
        self.offset += count
        return count

    def close(self):
        self.closed = True


class FakeOutputStream:
    def __init__(self):
        self.data = bytearray()
        self.closed = False
        self.flushed = False

    def write(self, values, offset, length):
        self.data.extend(int(values[offset + i]) & 0xFF for i in range(length))

    def flush(self):
        self.flushed = True

    def close(self):
        self.closed = True


class FakeResolver:
    def __init__(self, source=b""):
        self.input = FakeInputStream(source)
        self.output = FakeOutputStream()

    def openInputStream(self, _uri):
        return self.input

    def openOutputStream(self, _uri):
        return self.output


def fake_jarray(java_type):
    assert java_type == "b"
    return lambda values: list(values)


def test_saf_streams_round_trip_large_signed_byte_payload(tmp_path):
    source = bytes((i * 37) % 256 for i in range(200_123))
    resolver = FakeResolver(source)

    received = android_storage.read_uri_bytes(
        resolver, "content://test/source", fake_jarray, chunk_size=8192
    )
    assert received == source
    assert resolver.input.closed

    target_resolver = FakeResolver()
    written = android_storage.write_uri_bytes(
        target_resolver, "content://test/target", received, fake_jarray,
        chunk_size=4093,
    )
    assert written == len(source)
    assert bytes(target_resolver.output.data) == source
    assert target_resolver.output.flushed
    assert target_resolver.output.closed

    local = tmp_path / "opened_save.imlsave"
    android_storage.atomic_write_bytes(local, received)
    assert local.read_bytes() == source


def test_saf_rejects_missing_android_streams():
    class EmptyResolver:
        def openInputStream(self, _uri):
            return None

        def openOutputStream(self, _uri):
            return None

    import pytest
    with pytest.raises(OSError, match="无法读取"):
        android_storage.read_uri_bytes(EmptyResolver(), "content://missing", fake_jarray)
    with pytest.raises(OSError, match="无法写入"):
        android_storage.write_uri_bytes(EmptyResolver(), "content://missing", b"x", fake_jarray)


def test_activity_result_is_dispatched_to_kivy_clock():
    source = (Path(__file__).resolve().parents[1] / "main.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    mobile_editor = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "MobileEditor")
    methods = {n.name: n for n in mobile_editor.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}

    callback_calls = [n for n in ast.walk(methods["_on_activity_result"]) if isinstance(n, ast.Call)]
    assert any(isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name)
               and n.func.value.id == "Clock" and n.func.attr == "schedule_once"
               for n in callback_calls)

    handler_source = ast.get_source_segment(source, methods["_handle_activity_result"])
    assert "android_storage.read_uri_bytes" in handler_source
    assert "android_storage.write_uri_bytes" in handler_source
    assert "self.load_save(local)" in handler_source

    load_source = ast.get_source_segment(source, methods["load_save"])
    assert "self.toast('导入成功'" in load_source
    assert "return True" in load_source
