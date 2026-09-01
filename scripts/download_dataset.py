"""Download and validate the Amazon Reviews 2023 Video Games source files."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import shutil
import time
import urllib.request
from concurrent.futures import Future, ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

DATASET_NAME: Final[str] = "amazon_reviews_2023_video_games"
DOWNLOAD_CHUNK_SIZE_BYTES: Final[int] = 1_048_576
DOWNLOAD_TIMEOUT_SECONDS: Final[int] = 120
PROGRESS_INTERVAL_SECONDS: Final[float] = 5.0
MINIMUM_FREE_SPACE_BUFFER_BYTES: Final[int] = 2_000_000_000
DEFAULT_MAX_STORAGE_BYTES: Final[int] = 20_000_000_000
HTTP_PARTIAL_CONTENT_STATUS: Final[int] = 206
PARALLEL_DOWNLOAD_WORKER_COUNT: Final[int] = 8
USER_AGENT: Final[str] = "data-copilot-dataset-downloader/0.1"


@dataclass(frozen=True, slots=True)
class DatasetFile:
    """Describe one immutable source file."""

    file_name: str
    source_url: str


@dataclass(frozen=True, slots=True)
class DownloadResult:
    """Record the validated local state of one source file."""

    file_name: str
    source_url: str
    local_path: str
    size_bytes: int
    sha256: str
    status: str


@dataclass(frozen=True, slots=True)
class ByteRange:
    """Describe one inclusive HTTP byte range and its local segment index."""

    segment_index: int
    start_bytes: int
    end_bytes: int

    @property
    def size_bytes(self) -> int:
        """Return the number of bytes represented by the inclusive range."""
        return self.end_bytes - self.start_bytes + 1


DATASET_FILES: Final[tuple[DatasetFile, ...]] = (
    DatasetFile(
        file_name="Video_Games.jsonl.gz",
        source_url=(
            "https://mcauleylab.ucsd.edu/public_datasets/data/amazon_2023/"
            "raw/review_categories/Video_Games.jsonl.gz"
        ),
    ),
    DatasetFile(
        file_name="meta_Video_Games.jsonl.gz",
        source_url=(
            "https://mcauleylab.ucsd.edu/public_datasets/data/amazon_2023/"
            "raw/meta_categories/meta_Video_Games.jsonl.gz"
        ),
    ),
)


class DatasetDownloadError(RuntimeError):
    """Raised when a source file cannot be downloaded or validated safely."""


def create_http_request(
    source_url: str,
    *,
    method: str = "GET",
    range_start_bytes: int | None = None,
) -> urllib.request.Request:
    """Create a request with stable headers and optional byte-range resumption."""
    request_headers = {"User-Agent": USER_AGENT}
    if range_start_bytes is not None:
        request_headers["Range"] = f"bytes={range_start_bytes}-"

    return urllib.request.Request(
        source_url,
        headers=request_headers,
        method=method,
    )


def request_remote_file_size_bytes(source_url: str) -> int:
    """Read the expected file size without downloading its body."""
    request = create_http_request(source_url, method="HEAD")
    with urllib.request.urlopen(
        request,
        timeout=DOWNLOAD_TIMEOUT_SECONDS,
    ) as response:
        content_length = response.headers.get("Content-Length")

    if content_length is None:
        message = f"Source did not provide Content-Length: {source_url}"
        raise DatasetDownloadError(message)

    remote_file_size_bytes = int(content_length)
    if remote_file_size_bytes <= 0:
        message = f"Source reported an invalid file size: {source_url}"
        raise DatasetDownloadError(message)

    return remote_file_size_bytes


def calculate_file_sha256(file_path: Path) -> str:
    """Calculate a SHA-256 digest without loading the complete file into memory."""
    sha256_digest = hashlib.sha256()
    with file_path.open("rb") as source_file:
        while file_chunk := source_file.read(DOWNLOAD_CHUNK_SIZE_BYTES):
            sha256_digest.update(file_chunk)

    return sha256_digest.hexdigest()


def validate_gzip_file(file_path: Path) -> None:
    """Read the entire compressed stream so truncated files fail validation."""
    try:
        with gzip.open(file_path, "rb") as compressed_file:
            while compressed_file.read(DOWNLOAD_CHUNK_SIZE_BYTES):
                pass
    except (EOFError, gzip.BadGzipFile, OSError) as error:
        message = f"Gzip validation failed for {file_path}."
        raise DatasetDownloadError(message) from error


def read_max_storage_bytes() -> int:
    """Read the managed storage limit from the environment."""
    raw_max_storage_bytes = os.getenv(
        "DATA_COPILOT_MAX_STORAGE_BYTES",
        str(DEFAULT_MAX_STORAGE_BYTES),
    )
    max_storage_bytes = int(raw_max_storage_bytes)
    if max_storage_bytes <= 0:
        raise ValueError("DATA_COPILOT_MAX_STORAGE_BYTES must be greater than zero.")

    return max_storage_bytes


def calculate_directory_size_bytes(directory_path: Path) -> int:
    """Calculate regular-file usage without following symbolic links."""
    if not directory_path.exists():
        return 0

    total_size_bytes = 0
    pending_directory_paths = [directory_path]

    while pending_directory_paths:
        current_directory_path = pending_directory_paths.pop()
        with os.scandir(current_directory_path) as directory_entries:
            for directory_entry in directory_entries:
                if directory_entry.is_symlink():
                    continue
                if directory_entry.is_dir(follow_symlinks=False):
                    pending_directory_paths.append(Path(directory_entry.path))
                    continue
                if directory_entry.is_file(follow_symlinks=False):
                    total_size_bytes += directory_entry.stat(follow_symlinks=False).st_size

    return total_size_bytes


def validate_storage_capacity(
    project_root: Path,
    destination_directory: Path,
    additional_required_bytes: int,
) -> None:
    """Reject a download that would violate disk or managed-storage limits."""
    disk_usage = shutil.disk_usage(destination_directory)
    required_free_bytes = additional_required_bytes + MINIMUM_FREE_SPACE_BUFFER_BYTES
    if disk_usage.free < required_free_bytes:
        message = (
            "Insufficient free disk space: "
            f"required_bytes={required_free_bytes} free_bytes={disk_usage.free}"
        )
        raise DatasetDownloadError(message)

    max_storage_bytes = read_max_storage_bytes()
    current_managed_storage_bytes = calculate_directory_size_bytes(project_root / "data")
    projected_managed_storage_bytes = current_managed_storage_bytes + additional_required_bytes
    if projected_managed_storage_bytes > max_storage_bytes:
        message = (
            "Download would exceed managed storage budget: "
            f"projected_bytes={projected_managed_storage_bytes} "
            f"max_bytes={max_storage_bytes}"
        )
        raise DatasetDownloadError(message)


def report_download_progress(
    file_name: str,
    downloaded_size_bytes: int,
    expected_size_bytes: int,
) -> None:
    """Print one structured progress event."""
    completion_percentage = downloaded_size_bytes / expected_size_bytes * 100
    print(
        "download_progress "
        f"file_name={file_name} "
        f"downloaded_bytes={downloaded_size_bytes} "
        f"expected_bytes={expected_size_bytes} "
        f"completion_percentage={completion_percentage:.2f}",
        flush=True,
    )


def build_byte_ranges(
    start_bytes: int,
    end_exclusive_bytes: int,
    maximum_range_count: int,
) -> tuple[ByteRange, ...]:
    """Split a remaining interval into contiguous inclusive byte ranges."""
    if start_bytes < 0:
        raise ValueError("start_bytes must not be negative.")
    if end_exclusive_bytes < start_bytes:
        raise ValueError("end_exclusive_bytes must not be smaller than start_bytes.")
    if maximum_range_count <= 0:
        raise ValueError("maximum_range_count must be greater than zero.")
    if start_bytes == end_exclusive_bytes:
        return ()

    remaining_size_bytes = end_exclusive_bytes - start_bytes
    range_count = min(maximum_range_count, remaining_size_bytes)
    target_range_size_bytes = (remaining_size_bytes + range_count - 1) // range_count
    byte_ranges: list[ByteRange] = []
    range_start_bytes = start_bytes
    segment_index = 0

    while range_start_bytes < end_exclusive_bytes:
        range_end_bytes = (
            min(
                range_start_bytes + target_range_size_bytes,
                end_exclusive_bytes,
            )
            - 1
        )
        byte_ranges.append(
            ByteRange(
                segment_index=segment_index,
                start_bytes=range_start_bytes,
                end_bytes=range_end_bytes,
            )
        )
        range_start_bytes = range_end_bytes + 1
        segment_index += 1

    return tuple(byte_ranges)


def download_byte_range(
    dataset_file: DatasetFile,
    byte_range: ByteRange,
    segment_file_path: Path,
) -> Path:
    """Download one resumable byte range into its own temporary segment."""
    existing_segment_size_bytes = (
        segment_file_path.stat().st_size if segment_file_path.exists() else 0
    )
    if existing_segment_size_bytes > byte_range.size_bytes:
        message = (
            f"Segment is larger than expected: {segment_file_path} "
            f"actual_bytes={existing_segment_size_bytes} "
            f"expected_bytes={byte_range.size_bytes}"
        )
        raise DatasetDownloadError(message)
    if existing_segment_size_bytes == byte_range.size_bytes:
        print(
            "range_reused "
            f"file_name={dataset_file.file_name} "
            f"segment_index={byte_range.segment_index}",
            flush=True,
        )
        return segment_file_path

    requested_start_bytes = byte_range.start_bytes + existing_segment_size_bytes
    request = create_http_request(dataset_file.source_url)
    request.add_header("Range", f"bytes={requested_start_bytes}-{byte_range.end_bytes}")

    with urllib.request.urlopen(
        request,
        timeout=DOWNLOAD_TIMEOUT_SECONDS,
    ) as response:
        if response.getcode() != HTTP_PARTIAL_CONTENT_STATUS:
            message = (
                "Source did not honor the requested byte range: "
                f"file_name={dataset_file.file_name} "
                f"segment_index={byte_range.segment_index}"
            )
            raise DatasetDownloadError(message)

        downloaded_segment_size_bytes = existing_segment_size_bytes
        last_progress_at = time.monotonic()
        with segment_file_path.open("ab") as segment_file:
            while response_chunk := response.read(DOWNLOAD_CHUNK_SIZE_BYTES):
                segment_file.write(response_chunk)
                downloaded_segment_size_bytes += len(response_chunk)

                current_time = time.monotonic()
                if current_time - last_progress_at >= PROGRESS_INTERVAL_SECONDS:
                    print(
                        "range_progress "
                        f"file_name={dataset_file.file_name} "
                        f"segment_index={byte_range.segment_index} "
                        f"downloaded_bytes={downloaded_segment_size_bytes} "
                        f"expected_bytes={byte_range.size_bytes}",
                        flush=True,
                    )
                    last_progress_at = current_time

    actual_segment_size_bytes = segment_file_path.stat().st_size
    if actual_segment_size_bytes != byte_range.size_bytes:
        message = (
            f"Range download has unexpected size: {segment_file_path} "
            f"actual_bytes={actual_segment_size_bytes} "
            f"expected_bytes={byte_range.size_bytes}"
        )
        raise DatasetDownloadError(message)

    print(
        "range_completed "
        f"file_name={dataset_file.file_name} "
        f"segment_index={byte_range.segment_index} "
        f"size_bytes={actual_segment_size_bytes}",
        flush=True,
    )
    return segment_file_path


def download_remaining_ranges(
    dataset_file: DatasetFile,
    destination_directory: Path,
    start_bytes: int,
    expected_size_bytes: int,
) -> tuple[Path, ...]:
    """Download all bytes after a preserved sequential prefix in parallel."""
    byte_ranges = build_byte_ranges(
        start_bytes,
        expected_size_bytes,
        PARALLEL_DOWNLOAD_WORKER_COUNT,
    )
    if not byte_ranges:
        return ()

    future_ranges: dict[Future[Path], ByteRange] = {}
    completed_segment_paths: dict[int, Path] = {}
    with ThreadPoolExecutor(
        max_workers=min(PARALLEL_DOWNLOAD_WORKER_COUNT, len(byte_ranges)),
        thread_name_prefix="dataset-download",
    ) as executor:
        for byte_range in byte_ranges:
            segment_file_path = destination_directory / (
                f"{dataset_file.file_name}.range-{byte_range.segment_index:03d}.part"
            )
            future = executor.submit(
                download_byte_range,
                dataset_file,
                byte_range,
                segment_file_path,
            )
            future_ranges[future] = byte_range

        for future in as_completed(future_ranges):
            byte_range = future_ranges[future]
            completed_segment_paths[byte_range.segment_index] = future.result()

    return tuple(completed_segment_paths[byte_range.segment_index] for byte_range in byte_ranges)


def assemble_downloaded_file(
    sequential_prefix_path: Path,
    segment_file_paths: tuple[Path, ...],
    assembled_file_path: Path,
) -> None:
    """Assemble a preserved prefix and ordered ranges into one gzip file."""
    with assembled_file_path.open("wb") as assembled_file:
        if sequential_prefix_path.exists():
            with sequential_prefix_path.open("rb") as sequential_prefix_file:
                shutil.copyfileobj(
                    sequential_prefix_file,
                    assembled_file,
                    DOWNLOAD_CHUNK_SIZE_BYTES,
                )

        for segment_file_path in segment_file_paths:
            with segment_file_path.open("rb") as segment_file:
                shutil.copyfileobj(
                    segment_file,
                    assembled_file,
                    DOWNLOAD_CHUNK_SIZE_BYTES,
                )


def download_file(
    dataset_file: DatasetFile,
    destination_directory: Path,
    expected_size_bytes: int,
) -> DownloadResult:
    """Download one file atomically, resuming a partial transfer when supported."""
    final_file_path = destination_directory / dataset_file.file_name
    partial_file_path = destination_directory / f"{dataset_file.file_name}.part"

    if final_file_path.exists():
        actual_size_bytes = final_file_path.stat().st_size
        if actual_size_bytes != expected_size_bytes:
            message = (
                f"Existing file has unexpected size: {final_file_path} "
                f"actual_bytes={actual_size_bytes} expected_bytes={expected_size_bytes}"
            )
            raise DatasetDownloadError(message)

        print(f"validating_existing_file file_name={dataset_file.file_name}", flush=True)
        validate_gzip_file(final_file_path)
        return DownloadResult(
            file_name=dataset_file.file_name,
            source_url=dataset_file.source_url,
            local_path=str(final_file_path),
            size_bytes=actual_size_bytes,
            sha256=calculate_file_sha256(final_file_path),
            status="reused",
        )

    resumed_size_bytes = partial_file_path.stat().st_size if partial_file_path.exists() else 0
    if resumed_size_bytes > expected_size_bytes:
        message = (
            f"Partial file is larger than expected: {partial_file_path} "
            f"partial_bytes={resumed_size_bytes} expected_bytes={expected_size_bytes}"
        )
        raise DatasetDownloadError(message)

    print(
        "parallel_download_started "
        f"file_name={dataset_file.file_name} "
        f"preserved_prefix_bytes={resumed_size_bytes} "
        f"worker_count={PARALLEL_DOWNLOAD_WORKER_COUNT}",
        flush=True,
    )
    segment_file_paths = download_remaining_ranges(
        dataset_file,
        destination_directory,
        resumed_size_bytes,
        expected_size_bytes,
    )
    assembled_file_path = destination_directory / (f"{dataset_file.file_name}.assembled.part")
    assemble_downloaded_file(
        partial_file_path,
        segment_file_paths,
        assembled_file_path,
    )

    actual_size_bytes = assembled_file_path.stat().st_size
    report_download_progress(
        dataset_file.file_name,
        actual_size_bytes,
        expected_size_bytes,
    )
    if actual_size_bytes != expected_size_bytes:
        message = (
            f"Downloaded file has unexpected size: {assembled_file_path} "
            f"actual_bytes={actual_size_bytes} expected_bytes={expected_size_bytes}"
        )
        raise DatasetDownloadError(message)

    print(f"validating_gzip file_name={dataset_file.file_name}", flush=True)
    validate_gzip_file(assembled_file_path)

    # Invariant: The final path becomes visible only after size and gzip checks pass.
    assembled_file_path.replace(final_file_path)
    partial_file_path.unlink(missing_ok=True)
    for segment_file_path in segment_file_paths:
        segment_file_path.unlink(missing_ok=True)
    file_sha256 = calculate_file_sha256(final_file_path)

    return DownloadResult(
        file_name=dataset_file.file_name,
        source_url=dataset_file.source_url,
        local_path=str(final_file_path),
        size_bytes=actual_size_bytes,
        sha256=file_sha256,
        status="downloaded",
    )


def write_manifest(
    manifest_path: Path,
    download_results: list[DownloadResult],
) -> None:
    """Write the completed download manifest atomically."""
    manifest_payload = {
        "dataset_name": DATASET_NAME,
        "completed_at": datetime.now(UTC).isoformat(),
        "status": "completed",
        "total_size_bytes": sum(result.size_bytes for result in download_results),
        "files": [asdict(result) for result in download_results],
    }
    temporary_manifest_path = manifest_path.with_suffix(".json.part")
    temporary_manifest_path.write_text(
        json.dumps(manifest_payload, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    temporary_manifest_path.replace(manifest_path)


def parse_arguments() -> argparse.Namespace:
    """Parse command-line arguments."""
    project_root = Path(__file__).resolve().parents[1]
    argument_parser = argparse.ArgumentParser(
        description="Download the Video Games files for Amazon Reviews 2023.",
    )
    argument_parser.add_argument(
        "--destination-directory",
        type=Path,
        default=project_root / "data" / "raw",
    )
    argument_parser.add_argument(
        "--manifest-path",
        type=Path,
        default=project_root / "data" / "manifests" / "download_manifest.json",
    )
    return argument_parser.parse_args()


def main() -> int:
    """Download every configured source and produce a validated manifest."""
    arguments = parse_arguments()
    project_root = Path(__file__).resolve().parents[1]
    destination_directory = Path(arguments.destination_directory).resolve()
    manifest_path = Path(arguments.manifest_path).resolve()
    destination_directory.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)

    expected_sizes_by_file_name = {
        dataset_file.file_name: request_remote_file_size_bytes(dataset_file.source_url)
        for dataset_file in DATASET_FILES
    }
    additional_required_bytes = sum(
        max(
            expected_sizes_by_file_name[dataset_file.file_name]
            - (destination_directory / dataset_file.file_name).stat().st_size,
            0,
        )
        if (destination_directory / dataset_file.file_name).exists()
        else expected_sizes_by_file_name[dataset_file.file_name]
        for dataset_file in DATASET_FILES
    )
    validate_storage_capacity(
        project_root,
        destination_directory,
        additional_required_bytes,
    )

    print(
        "download_started "
        f"dataset_name={DATASET_NAME} "
        f"additional_required_bytes={additional_required_bytes}",
        flush=True,
    )

    download_results = [
        download_file(
            dataset_file,
            destination_directory,
            expected_sizes_by_file_name[dataset_file.file_name],
        )
        for dataset_file in DATASET_FILES
    ]
    write_manifest(manifest_path, download_results)

    print(
        "download_completed "
        f"dataset_name={DATASET_NAME} "
        f"total_size_bytes={sum(result.size_bytes for result in download_results)} "
        f"manifest_path={manifest_path}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
