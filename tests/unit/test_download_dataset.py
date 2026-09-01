"""Tests for deterministic dataset download helpers."""

import gzip
import json
import urllib.request
from io import BytesIO
from itertools import pairwise
from pathlib import Path
from types import TracebackType
from typing import Self

import pytest

from scripts.download_dataset import (
    ByteRange,
    DatasetDownloadError,
    DatasetFile,
    DownloadResult,
    build_byte_ranges,
    calculate_file_sha256,
    download_byte_range,
    validate_gzip_file,
    write_manifest,
)


class PartialContentResponse:
    """Provide the subset of an HTTP response needed by the downloader."""

    def __init__(self, response_body: bytes) -> None:
        self._response_stream = BytesIO(response_body)

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exception_type: type[BaseException] | None,
        exception: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._response_stream.close()

    def getcode(self) -> int:
        """Return the HTTP Partial Content status."""
        return 206

    def read(self, maximum_size_bytes: int = -1) -> bytes:
        """Read a response chunk from the in-memory stream."""
        return self._response_stream.read(maximum_size_bytes)


def test_calculates_sha256_for_local_file(tmp_path: Path) -> None:
    file_path = tmp_path / "content.bin"
    file_path.write_bytes(b"data-copilot")

    file_sha256 = calculate_file_sha256(file_path)

    assert file_sha256 == "e47d3af788c17c8c0116c495a2cfb1d7079796ebbab18aaf4b4b8c4e54159daa"


def test_validates_complete_gzip_file(tmp_path: Path) -> None:
    file_path = tmp_path / "content.jsonl.gz"
    with gzip.open(file_path, "wb") as compressed_file:
        compressed_file.write(b'{"rating": 5}\n')

    validate_gzip_file(file_path)


def test_rejects_invalid_gzip_file(tmp_path: Path) -> None:
    file_path = tmp_path / "invalid.jsonl.gz"
    file_path.write_bytes(b"not-a-gzip-file")

    with pytest.raises(DatasetDownloadError, match="Gzip validation failed"):
        validate_gzip_file(file_path)


def test_writes_completed_manifest_atomically(tmp_path: Path) -> None:
    manifest_path = tmp_path / "download_manifest.json"
    download_results = [
        DownloadResult(
            file_name="reviews.jsonl.gz",
            source_url="https://example.test/reviews.jsonl.gz",
            local_path="data/raw/reviews.jsonl.gz",
            size_bytes=100,
            sha256="abc",
            status="downloaded",
        )
    ]

    write_manifest(manifest_path, download_results)

    manifest_payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest_payload["status"] == "completed"
    assert manifest_payload["total_size_bytes"] == 100
    assert not manifest_path.with_suffix(".json.part").exists()


def test_builds_contiguous_byte_ranges() -> None:
    byte_ranges = build_byte_ranges(
        start_bytes=10,
        end_exclusive_bytes=30,
        maximum_range_count=3,
    )

    assert byte_ranges[0].start_bytes == 10
    assert byte_ranges[-1].end_bytes == 29
    assert sum(byte_range.size_bytes for byte_range in byte_ranges) == 20
    assert all(
        current_range.end_bytes + 1 == next_range.start_bytes
        for current_range, next_range in pairwise(byte_ranges)
    )


def test_resumes_range_after_partial_download_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dataset_file = DatasetFile(
        file_name="reviews.jsonl.gz",
        source_url="https://example.test/reviews.jsonl.gz",
    )
    byte_range = ByteRange(segment_index=0, start_bytes=0, end_bytes=9)
    segment_file_path = tmp_path / "reviews.jsonl.gz.range-000.part"
    segment_file_path.write_bytes(b"abcd")
    response_bodies = iter((b"ef", b"ghij"))
    requested_ranges: list[str | None] = []

    def open_partial_response(
        request: urllib.request.Request,
        *,
        timeout: int,
    ) -> PartialContentResponse:
        assert timeout > 0
        requested_ranges.append(request.get_header("Range"))
        return PartialContentResponse(next(response_bodies))

    monkeypatch.setattr(urllib.request, "urlopen", open_partial_response)

    with pytest.raises(DatasetDownloadError, match="unexpected size"):
        download_byte_range(dataset_file, byte_range, segment_file_path)

    assert segment_file_path.read_bytes() == b"abcdef"

    completed_segment_path = download_byte_range(
        dataset_file,
        byte_range,
        segment_file_path,
    )

    assert requested_ranges == ["bytes=4-9", "bytes=6-9"]
    assert completed_segment_path.read_bytes() == b"abcdefghij"
