import tempfile
import unittest
from pathlib import Path

from tools.mod_manager import PATHS, move_all, state


class ModManagerTests(unittest.TestCase):
    def make_payload(self, root: Path) -> tuple[Path, Path]:
        payload, game = root / "kit" / "payload", root / "game"
        payload.mkdir(parents=True)
        game.mkdir()
        for name in PATHS:
            path = payload / name
            if name in ("BepInEx", "dotnet"):
                path.mkdir()
                (path / "marker.txt").write_text(name, encoding="utf-8")
            else:
                path.write_text(name, encoding="utf-8")
        return payload, game

    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            payload, game = self.make_payload(Path(tmp))
            self.assertEqual(state(payload, game), "disabled")
            move_all(payload, game)
            self.assertEqual(state(payload, game), "enabled")
            move_all(game, payload)
            self.assertEqual(state(payload, game), "disabled")

    def test_conflict_refuses_without_partial_move(self):
        with tempfile.TemporaryDirectory() as tmp:
            payload, game = self.make_payload(Path(tmp))
            (game / "winhttp.dll").write_text("existing", encoding="utf-8")
            with self.assertRaises(RuntimeError):
                move_all(payload, game)
            self.assertEqual((payload / "BepInEx" / "marker.txt").read_text(), "BepInEx")
            self.assertEqual((game / "winhttp.dll").read_text(), "existing")


if __name__ == "__main__":
    unittest.main()
