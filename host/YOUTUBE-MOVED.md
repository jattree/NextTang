# The YouTube CLI moved

On 2026-12-09 `host/youtube/` (the `nexttang-youtube` CLI for the JonOverDoesIt channel), its tests
(`tests/test_youtube_*.py`, `tests/youtube_support.py`) and `docs/youtube-cli.md` moved to
`~/Dev_Projects/YT/tools/jonoverdoesit-youtube/`, with every other YouTube file.

Its settings and login are unchanged: `~/.config/nexttang-youtube/`.

`scripts/check_repo.py` still refuses `host/youtube/token.json`, so a stray token can't be committed here.
