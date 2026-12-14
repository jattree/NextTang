"""The card builder produces the documented layout from user-supplied files."""

from pathlib import Path
import tempfile
import unittest

from tools.storage.make_card import ROM_SIZE, Report, build, check_existing


class MakeCardTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        root = Path(self.temporary.name)
        self.card = root / "card"
        self.card.mkdir()
        self.rom = root / "48.rom"
        self.rom.write_bytes(bytes(ROM_SIZE))
        self.short_rom = root / "short.rom"
        self.short_rom.write_bytes(bytes(100))
        self.games = root / "games"
        self.games.mkdir()
        (self.games / "Manic Miner.tzx").write_bytes(b"tzx")
        (self.games / "notes.txt").write_bytes(b"x")
        self.pack = root / "Jetpac.ntsp"
        self.pack.write_bytes(b"pack")

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_roms_and_games_land_in_the_documented_paths(self) -> None:
        report = build(
            self.card,
            {"rom_48": self.rom, "rom_128_0": self.rom, "rom_128_1": None},
            {"classic48": [self.games], "spec256": [self.pack]},
            write=True,
        )
        self.assertTrue(report.ok, report.problems)
        self.assertTrue((self.card / "machines/nexttang/roms/48.rom").is_file())
        self.assertTrue((self.card / "machines/nexttang/roms/128-0.rom").is_file())
        self.assertFalse((self.card / "machines/nexttang/roms/128-1.rom").exists())
        self.assertTrue((self.card / "games/Classic48/Manic Miner.tzx").is_file())
        self.assertFalse((self.card / "games/Classic48/notes.txt").exists())
        self.assertTrue((self.card / "games/Spec256/Jetpac.ntsp").is_file())
        self.assertTrue((self.card / "games/Classic128").is_dir())
        self.assertTrue(any("128-1.rom" in line for line in report.skipped))
        self.assertTrue(any("notes.txt" in line for line in report.skipped))

    def test_a_wrong_size_rom_is_a_problem_and_is_not_copied(self) -> None:
        report = build(self.card, {"rom_48": self.short_rom}, {}, write=True)
        self.assertFalse(report.ok)
        self.assertIn("100 bytes", report.problems[0])
        self.assertFalse((self.card / "machines/nexttang/roms/48.rom").exists())

    def test_rerun_preserves_content_and_catches_fat_case_collisions(self) -> None:
        roms = {"rom_48": self.rom}
        games = {"spec256": [self.pack]}
        for _ in range(2):
            self.assertTrue(build(self.card, roms, games, write=True).ok)
        self.rom.write_bytes(b"x" * ROM_SIZE)
        other = self.games / "JETPAC.NTSP"
        other.write_bytes(b"different")
        report = build(self.card, roms, {"spec256": [other]}, write=True)
        self.assertEqual(len(report.problems), 2)
        self.assertEqual((self.card / "machines/nexttang/roms/48.rom").read_bytes(), bytes(ROM_SIZE))
        self.assertEqual((self.card / "games/Spec256/Jetpac.ntsp").read_bytes(), b"pack")

    def test_refuses_to_write_through_a_card_link(self) -> None:
        (self.card / "machines").symlink_to(self.games, target_is_directory=True)
        self.assertFalse(build(self.card, {"rom_48": self.rom}, {}, write=True).ok)
        self.assertFalse((self.games / "nexttang").exists())

    def test_check_reports_an_existing_layout_without_writing(self) -> None:
        build(self.card, {"rom_48": self.rom}, {"classic48": [self.games]}, write=True)
        report = Report([], [], [])
        check_existing(self.card, report)
        self.assertTrue(report.ok)
        self.assertTrue(any("48.rom: present" in line for line in report.placed))
        self.assertTrue(any("Classic48: 1 file" in line for line in report.placed))
        self.assertTrue(any("games/Spec256: 0 file" in line for line in report.placed))


if __name__ == "__main__":
    unittest.main()
