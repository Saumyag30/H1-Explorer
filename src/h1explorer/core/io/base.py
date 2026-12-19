"""Reader plugin interface (spec 01 section 1)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, Protocol

import numpy as np

from h1explorer.core.models import IQHeader


@dataclass
class ReaderHints:
    """Values a file format cannot store; taken from the instrument profile or the user."""
    sample_rate: float | None = None
    center_freq: float | None = None
    start_time: str | None = None
    dtype: str | None = None


class IQReader(Protocol):
    name: str
    extensions: tuple[str, ...]

    def sniff(self, path: Path) -> bool: ...

    def read_header(self, path: Path, hints: ReaderHints | None = None) -> IQHeader: ...

    def iter_chunks(self, path: Path, header: IQHeader, chunk_samples: int) -> Iterator[np.ndarray]:
        """Yield complex64 blocks scaled to [-1, 1). A trailing partial chunk is dropped."""

    def clip_fraction(self, path: Path, header: IQHeader, max_chunks: int = 10) -> float: ...
