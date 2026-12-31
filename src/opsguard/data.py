"""Authorized benchmark acquisition and typed BGL parsing.

The first column is an annotation, not an observed deployment field.
Raw message, node/host identifiers and original lines never enter public reports.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime
import hashlib
import json
import os
from pathlib import Path
import random
import re
import urllib.error
import urllib.request
import zipfile

FULL_URL = "https://zenodo.org/records/8196385/files/BGL.zip?download=1"
SAMPLE_URL = "https://raw.githubusercontent.com/logpai/loghub/dd61d0952749ee7963bde24220d1be5ede023033/BGL/BGL_2k.log"
FULL_MD5 = "4452953c470f2d95fcb32d5f6e733f7a"
SAMPLE_SHA256 = "2a819ea540909db682005c9cf948387a40729b5c2e9f19d430e29ce704825496"
DATASET_SOURCE = "https://github.com/logpai/loghub/tree/master/BGL"
PAPER = "https://arxiv.org/abs/2008.06448"
SEED = 42
LOGHUB_LICENSE_NOTICE = (
    "The datasets are freely available for research or academic work, subject to the "
    "following condition: For any usage or distribution of the loghub datasets, please "
    "refer to the loghub repository URL (https://github.com/logpai/loghub) and cite the "
    "loghub paper (Loghub: A Large Collection of System Log Datasets for AI-driven Log Analytics) "
    "where applicable. The above license notice shall be included in all copies of the datasets."
)
# Remove tokens that could reveal credentials, addresses, stable identifiers, or raw values.
_CREDENTIAL = re.compile(r"(?i)\b(?:password|passwd|secret|token|apikey|api[_ -]?key|authorization)\s*[:=]\s*\S+")
_EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_IP = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_IPV6 = re.compile(r"(?i)(?<!\w)(?:[0-9a-f]{0,4}:){2,}[0-9a-f]{0,4}(?!\w)")
_HEX = re.compile(r"(?i)\b0x[0-9a-f]+\b|\b[0-9a-f]{12,}\b")
_NODE = re.compile(r"(?i)\bR\d{2}-[^\s,;]+")
_NUMBER = re.compile(r"\b\d+(?:\.\d+)?\b")
_PATH = re.compile(r"(?:/[^\s,;:]+){2,}|\b[A-Za-z]:\\[^\s]+")
_WORD_FIELD = re.compile(r"^[A-Za-z0-9_-]{1,60}$")


class AcquisitionError(RuntimeError):
    pass


class ParseError(ValueError):
    pass


@dataclass(frozen=True)
class SourceSpec:
    mode: str
    url: str
    filename: str
    hash_algorithm: str
    expected_digest: str


SOURCES = {
    "sample": SourceSpec("sample", SAMPLE_URL, "BGL_2k.log", "sha256", SAMPLE_SHA256),
    "full": SourceSpec("full", FULL_URL, "BGL.zip", "md5", FULL_MD5),
}


@dataclass(frozen=True)
class EventFeatures:
    """Only observable event fields retained for research classification."""
    severity: str
    source: str
    component: str
    message: str


@dataclass(frozen=True)
class LogRecord:
    day: date
    event: EventFeatures
    alert: int


def normalize_message(text: str) -> str:
    """Bounded, conservative normalization. Not a complete secret scrubber.

    Never publish the normalized message either; ML only uses it transiently.
    """
    text = text[:4096]
    for pattern, replacement in (
        (_CREDENTIAL, " CREDENTIAL "), (_EMAIL, " EMAIL "), (_IP, " IP "),
        (_IPV6, " IP "), (_HEX, " HEX "), (_NODE, " NODE "),
        (_PATH, " PATH "), (_NUMBER, " NUMBER "),
    ):
        text = pattern.sub(replacement, text)
    return " ".join(text.lower().split())


def parse_line(raw: str) -> LogRecord:
    # label epoch date node timestamp node source component severity message
    fields = raw.split(maxsplit=9)
    if len(fields) != 10:
        raise ParseError("expected 10 BGL fields")
    tag, epoch, day, _node, stamp, _other_node, source, component, severity, message = fields
    try:
        int(epoch)
        d = date.fromisoformat(day.replace(".", "-"))
        if date.fromisoformat(stamp[:10]) != d:
            raise ValueError
        datetime.strptime(stamp, "%Y-%m-%d-%H.%M.%S.%f")
    except ValueError:
        raise ParseError("invalid BGL date, epoch or timestamp") from None
    if not all(_WORD_FIELD.fullmatch(value) for value in (source, component, severity)):
        raise ParseError("invalid categorical metadata")
    return LogRecord(d, EventFeatures(severity.upper(), source.upper(),
                    component.upper(), normalize_message(message)), int(tag != "-"))


def digest(path: Path, algorithm: str = "sha256") -> str:
    h = hashlib.new(algorithm)
    with path.open("rb") as f:
        while block := f.read(1 << 20):
            h.update(block)
    return h.hexdigest()


def _verify(path: Path, spec: SourceSpec):
    if not path.is_file():
        raise AcquisitionError(f"{spec.mode} source missing: run fetch --mode {spec.mode}")
    if digest(path, spec.hash_algorithm) != spec.expected_digest:
        raise AcquisitionError(f"{spec.mode} source checksum mismatch (do not use unverified data)")


def acquire(mode: str, directory: Path) -> dict:
    """Download the explicit source, verify published checksum, record provenance.

    No implicit fallback: caller must choose sample mode when full source fails.
    A failed or unverified download never becomes the active data source.
    """
    spec = SOURCES[mode]
    directory.mkdir(parents=True, exist_ok=True)
    destination = directory / spec.filename
    if not destination.is_file():
        temp = destination.with_name(destination.name + ".part")
        try:
            with urllib.request.urlopen(spec.url, timeout=45) as response, temp.open("wb") as out:
                limit = 80_000_000 if mode == "full" else 1_000_000
                size = 0
                while block := response.read(1 << 20):
                    size += len(block)
                    if size > limit:
                        raise AcquisitionError("download exceeds expected safety limit")
                    out.write(block)
            _verify(temp, spec)
            os.replace(temp, destination)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise AcquisitionError(f"{mode} source download failed: {type(exc).__name__}" +
                (f" HTTP {exc.code}" if isinstance(exc, urllib.error.HTTPError) else "")) from None
        finally:
            temp.unlink(missing_ok=True)
    _verify(destination, spec)
    notice = LOGHUB_LICENSE_NOTICE
    (directory / "LOGHUB_LICENSE_NOTICE.txt").write_text(notice + "\n")
    manifest = {
        "mode": mode, "dataset": "LogHub BGL", "url": spec.url, "source": DATASET_SOURCE,
        "paper": PAPER, "filename": spec.filename, "size_bytes": destination.stat().st_size,
        "verified_digest": {"algorithm": spec.hash_algorithm, "value": spec.expected_digest},
        "sha256": digest(destination),
        "license_notice": notice,
    }
    (directory / f"{mode}_provenance.json").write_text(json.dumps(manifest, indent=2) + "\n")
    return manifest


def iter_source_lines(mode: str, directory: Path):
    spec = SOURCES[mode]
    path = directory / spec.filename
    _verify(path, spec)
    if mode == "sample":
        with path.open("r", encoding="utf-8", errors="replace") as f:
            yield from f
    else:
        # Stream BGL.log without ever extracting paths from the archive.
        with zipfile.ZipFile(path) as archive:
            matches = [m for m in archive.infolist() if Path(m.filename).name == "BGL.log"]
            if len(matches) != 1 or matches[0].is_dir() or matches[0].file_size > 1_500_000_000:
                raise AcquisitionError("unexpected BGL archive contents")
            with archive.open(matches[0]) as stream:
                for raw in stream:
                    yield raw.decode("utf-8", errors="replace")


def collect(mode: str, directory: Path, fraction: float = 1.0, seed: int = SEED):
    """Parse all records, retain deterministic random fraction for bounded full runs.

    Day/population counts are calculated before sampling. For research reports,
    clearly distinguish complete population from retained evaluation data.
    """
    if not 0 < fraction <= 1:
        raise ValueError("sampling fraction must be in (0,1]")
    rng = random.Random(seed)
    counts = Counter()
    labels = Counter()
    retained = []
    malformed = lines = 0
    for raw in iter_source_lines(mode, directory):
        lines += 1
        try:
            row = parse_line(raw)
        except ParseError:
            malformed += 1
            continue
        counts[row.day] += 1
        labels[row.day] += row.alert
        if fraction == 1.0 or rng.random() < fraction:
            retained.append(row)
    if not counts or malformed / max(lines, 1) > 0.01:
        raise AcquisitionError("no usable records or malformed share exceeds 1%")
    return retained, {"lines": lines, "malformed": malformed, "valid": sum(counts.values()),
                      "alerts": sum(labels.values()), "counts": counts,
                      "labels": labels, "fraction": fraction, "seed": seed}
