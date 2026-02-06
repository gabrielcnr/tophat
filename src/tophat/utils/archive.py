"""Directory archive utilities using tarball."""

import io
import os
import tarfile
from pathlib import Path


def create_tarball(directory: Path) -> bytes:
    """Create a tarball from a directory.

    Args:
        directory: Path to the directory to archive.

    Returns:
        The tarball as bytes.

    Raises:
        ValueError: If the path is not a directory.
    """
    if not directory.is_dir():
        raise ValueError(f"Not a directory: {directory}")

    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as tar:
        # Use the directory name as the archive root
        tar.add(directory, arcname=directory.name)

    return buffer.getvalue()


def extract_tarball(data: bytes, destination: Path) -> Path:
    """Extract a tarball to a destination directory.

    Args:
        data: The tarball data.
        destination: Directory to extract to.

    Returns:
        Path to the extracted directory.

    Raises:
        ValueError: If destination is not a directory.
    """
    if not destination.is_dir():
        raise ValueError(f"Not a directory: {destination}")

    buffer = io.BytesIO(data)
    with tarfile.open(fileobj=buffer, mode="r") as tar:
        # Security: filter out absolute paths and parent references
        def safe_extract(tar: tarfile.TarFile, path: Path):
            for member in tar.getmembers():
                member_path = Path(member.name)
                # Skip absolute paths
                if member_path.is_absolute():
                    continue
                # Skip paths with parent references
                try:
                    (path / member_path).resolve().relative_to(path.resolve())
                except ValueError:
                    continue
                tar.extract(member, path)

        safe_extract(tar, destination)

        # Return the path to the extracted content
        members = tar.getnames()
        if members:
            # Get the root directory name
            root = members[0].split("/")[0]
            return destination / root

    return destination
