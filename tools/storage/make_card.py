#!/usr/bin/env python3
"""Lay out a NextTang SD card from the user's own ROMs and games.

The tool never ships a ROM or a game.  It copies what you point it at into the
layout the cores expect (docs/sd-card-layout.md), checks sizes and names, and
prints a report.  Point ``--card`` at the mounted FAT32 card or at a staging
directory you will copy to the card afterwards.  ``--check`` reads an existing
layout and reports without writing.
"""
from __future__ import annotations

import argparse
import hashlib
import filecmp
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

ROM_SIZE = 16384
ROM_TARGETS = {
    "rom_48": ("machines/nexttang/roms/48.rom", "48K core"),
    "rom_128_0": ("machines/nexttang/roms/128-0.rom", "128K core, ROM 0"),
    "rom_128_1": ("machines/nexttang/roms/128-1.rom", "128K core, ROM 1"),
}
GAME_FOLDERS = {
    "classic48": ("games/Classic48", {".tap", ".tzx"}),
    "classic128": ("games/Classic128", {".tap", ".tzx"}),
    "spec256": ("games/Spec256", {".ntsp"}),
}
MAX_NAME = 48  # the loader catalog keeps this many characters of a name


@dataclass
class Report:
    placed: list[str]
    skipped: list[str]
    problems: list[str]

    @property
    def ok(self) -> bool:
        return not self.problems


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def destination(card: Path, relative: str, report: Report) -> Path | None:
    """Respect FAT case folding on staging filesystems too. Never follow card links."""
    target = card
    for part in Path(relative).parts:
        matches = [p for p in target.iterdir() if p.name.casefold() == part.casefold()] if target.is_dir() else []
        if len(matches) > 1:
            report.problems.append(f"{relative}: ambiguous case variants in {target}")
            return None
        target = matches[0] if matches else target / part
        if target.is_symlink():
            report.problems.append(f"{relative}: refusing symlink {target}")
            return None
    return target


def copy_new(source: Path, target: Path, report: Report, write: bool) -> bool:
    if target.exists():
        if target.is_file() and filecmp.cmp(source, target, shallow=False):
            return True
        report.problems.append(f"{target}: refusing to replace existing content")
        return False
    if write:
        target.parent.mkdir(parents=True, exist_ok=True)
        with source.open("rb") as src, target.open("xb") as dst:
            try:
                shutil.copyfileobj(src, dst)
                dst.flush()
            except OSError:
                target.unlink(missing_ok=True)
                raise
    return True


def place_rom(source: Path | None, card: Path, key: str, report: Report, write: bool) -> None:
    relative, purpose = ROM_TARGETS[key]
    target = destination(card, relative, report)
    if target is None:
        return
    if source is None:
        if target.is_file():
            _check_rom(target, purpose, report, relative)
        else:
            report.skipped.append(f"{relative}: not supplied ({purpose} will show ERROR ROM)")
        return
    if not source.is_file():
        report.problems.append(f"{relative}: source not found: {source}")
        return
    size = source.stat().st_size
    if size != ROM_SIZE:
        report.problems.append(f"{relative}: {source.name} is {size} bytes, a Spectrum ROM is {ROM_SIZE}")
        return
    if not copy_new(source, target, report, write):
        return
    report.placed.append(f"{relative} <- {source.name} (sha256 {_digest(source)}…)")


def _check_rom(target: Path, purpose: str, report: Report, relative: str) -> None:
    size = target.stat().st_size
    if size != ROM_SIZE:
        report.problems.append(f"{relative}: present but {size} bytes, not {ROM_SIZE}")
    else:
        report.placed.append(f"{relative}: present (sha256 {_digest(target)}…)")


def place_games(sources: list[Path], card: Path, key: str, report: Report, write: bool) -> None:
    relative, extensions = GAME_FOLDERS[key]
    folder = destination(card, relative, report)
    if folder is None:
        return
    files: list[Path] = []
    for source in sources:
        if source.is_dir():
            files.extend(sorted(p for p in source.iterdir() if p.is_file()))
        elif source.is_file():
            files.append(source)
        else:
            report.problems.append(f"{relative}: source not found: {source}")
    for path in files:
        if path.suffix.lower() not in extensions:
            report.skipped.append(f"{relative}: {path.name} ignored, not one of {sorted(extensions)}")
            continue
        if len(path.name) > MAX_NAME:
            report.skipped.append(f"{relative}: {path.name} ignored, name longer than {MAX_NAME}")
            continue
        target = destination(card, f"{relative}/{path.name}", report)
        if target is None or not copy_new(path, target, report, write):
            continue
        report.placed.append(f"{relative}/{path.name} ({path.stat().st_size} bytes)")
    if not files and write:
        folder.mkdir(parents=True, exist_ok=True)


def check_existing(card: Path, report: Report) -> None:
    for key, (relative, purpose) in ROM_TARGETS.items():
        target = destination(card, relative, report)
        if target is None:
            continue
        if target.is_file():
            _check_rom(target, purpose, report, relative)
        else:
            report.skipped.append(f"{relative}: missing ({purpose} will show ERROR ROM)")
    for relative, extensions in GAME_FOLDERS.values():
        folder = destination(card, relative, report)
        if folder is None:
            continue
        if not folder.is_dir():
            report.skipped.append(f"{relative}: folder missing")
            continue
        count = sum(1 for p in folder.iterdir() if p.is_file() and p.suffix.lower() in extensions)
        report.placed.append(f"{relative}: {count} file(s)")


def build(card: Path, roms: dict[str, Path | None], games: dict[str, list[Path]],
          write: bool) -> Report:
    report = Report([], [], [])
    for key in ROM_TARGETS:
        place_rom(roms.get(key), card, key, report, write)
    for key in GAME_FOLDERS:
        place_games(games.get(key, []), card, key, report, write)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--card", required=True, type=Path,
                        help="mounted card root or a staging directory")
    parser.add_argument("--rom-48", type=Path, help="16 KiB 48K ROM image")
    parser.add_argument("--rom-128-0", type=Path, help="16 KiB 128K ROM 0 (editor)")
    parser.add_argument("--rom-128-1", type=Path, help="16 KiB 128K ROM 1 (48K BASIC)")
    parser.add_argument("--classic48", action="append", default=[], type=Path,
                        help="TAP/TZX file or folder for the 48K core (repeatable)")
    parser.add_argument("--classic128", action="append", default=[], type=Path,
                        help="TAP/TZX file or folder for the 128K core (repeatable)")
    parser.add_argument("--spec256", action="append", default=[], type=Path,
                        help=".ntsp pack file or folder for the Spec256 core (repeatable)")
    parser.add_argument("--check", action="store_true",
                        help="report on the existing layout without writing")
    arguments = parser.parse_args()

    if not arguments.card.is_dir():
        print(f"make_card: card directory not found: {arguments.card}", file=sys.stderr)
        return 2
    if arguments.check:
        report = Report([], [], [])
        check_existing(arguments.card, report)
    else:
        report = build(
            arguments.card,
            {"rom_48": arguments.rom_48, "rom_128_0": arguments.rom_128_0,
             "rom_128_1": arguments.rom_128_1},
            {"classic48": arguments.classic48, "classic128": arguments.classic128,
             "spec256": arguments.spec256},
            write=True,
        )
    for line in report.placed:
        print(f"ok       {line}")
    for line in report.skipped:
        print(f"skipped  {line}")
    for line in report.problems:
        print(f"problem  {line}")
    return 0 if report.ok else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except OSError as exc:
        sys.exit(f"make_card: {exc}")
