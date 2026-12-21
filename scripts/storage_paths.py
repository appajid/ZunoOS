"""Canonical image boundary checks that also support verified storage aliases."""
from pathlib import Path

def require_regular_image(path: Path, allowed_directory: Path) -> Path:
    image = path.resolve(strict=True)
    allowed = allowed_directory.resolve(strict=True)
    if not allowed.is_dir() or not image.is_file() or not image.is_relative_to(allowed):
        raise ValueError('Image must be a regular file inside the selected architecture test directory')
    return image
