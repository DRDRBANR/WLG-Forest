"""One-way WLG dialogue handoff. Run in the Windows project after fetching voices."""
from pathlib import Path
import os
import subprocess as sp
import tempfile

URL = "https://github.com/DRDRBANR/WLG-Forest.git"
BRANCH = "refs/heads/voices"
TYPES = {".h", ".hpp", ".cpp", ".inl", ".inc", ".csv", ".tsv", ".md", ".txt",
         ".json", ".srt", ".vtt", ".yarn", ".ink", ".yaml", ".yml", ".dialogue"}
WORDS = ("scenario", "dialog", "caption", "listing", "script", "story", "speech",
         "voice", "subtitle", "lines", "\u0441\u0446\u0435\u043d\u0430\u0440",
         "\u0440\u0435\u043f\u043b\u0438\u043a", "\u043b\u0438\u0441\u0442\u0438\u043d\u0433",
         "\u0434\u0438\u0430\u043b\u043e\u0433", "\u0441\u0443\u0431\u0442\u0438\u0442\u0440")

def git(*args, env=None):
    return sp.check_output(["git", *args], env=env).decode("utf-8").rstrip("\r\n")

def select_files():
    files = []
    for name in git("ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0"):
        p = Path(name)
        if p.suffix.lower() not in TYPES or p.is_symlink() or not p.is_file():
            continue
        direct = name.startswith("Gameplay/Winter/") or name == "Team/Win.md"
        listing = (len(p.parts) == 1 or name.startswith(("Gameplay/", "Design/Winter2026/", "Design/Audio/", "Design/Story/", "Design/Dialogue/", "Docs/", "Story/", "Dialogue/")))
        if not (direct or (listing and any(w in p.stem.lower() for w in WORDS))):
            continue
        if p.stat().st_size > 5_000_000 or b"\0" in p.read_bytes()[:4096]:
            print("Skipped large/binary file:", name)
            continue
        files.append(name)
    return files

def snapshot(base):
    files = select_files()
    if "Gameplay/Winter/WLGWinter.h" not in files:
        raise SystemExit("Open PowerShell in the root of WLG-Forest.")
    with tempfile.TemporaryDirectory() as d:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(d) / "index"), GIT_LITERAL_PATHSPECS="1")
        git("read-tree", base, env=env)
        for i in range(0, len(files), 40):
            git("add", "--", *files[i:i+40], env=env)
        tree = git("write-tree", env=env)
        if tree == git("rev-parse", base + "^{tree}"):
            return None
        print(git("-c", "core.quotePath=false", "diff", "--cached", "--stat", base, env=env))
        return git("commit-tree", tree, "-p", base, "-m", "[Win] Dialogue sources for the Mac voice session", env=env)

def main():
    if git("rev-parse", "--show-prefix") or os.getenv("GIT_INDEX_FILE"):
        raise SystemExit("Use a fresh shell in the root of WLG-Forest.")
    if git("remote", "get-url", "--all", "origin") != URL or git("remote", "get-url", "--push", "--all", "origin") != URL:
        raise SystemExit("Unexpected origin. No files sent.")
    base = git("rev-parse", "--verify", "FETCH_HEAD^{commit}")
    if git("ls-remote", "--heads", "origin", BRANCH) != base + "\t" + BRANCH:
        raise SystemExit("Run git fetch origin voices again.")
    if "One-way WLG dialogue handoff" not in git("show", base + ":voices.py"):
        raise SystemExit("Unexpected handoff branch.")
    query = 'select(.private == true and .owner.id == 63965977 and .permissions.push == true) | .full_name'
    name = sp.check_output(["gh", "api", "--hostname", "github.com", "repos/DRDRBANR/WLG-Forest", "--jq", query]).decode().strip()
    if name != "DRDRBANR/WLG-Forest":
        raise SystemExit("Private repository check failed. No files sent.")
    commit = snapshot(base)
    if not commit:
        print("Already up to date:", base[:10])
        return
    sp.run(["git", "push", "origin", commit + ":" + BRANCH], check=True)
    if git("ls-remote", "--heads", "origin", BRANCH) != commit + "\t" + BRANCH:
        raise SystemExit("Check origin/voices before retrying.")
    print("WLG voices OK", commit[:10])

if __name__ == "__main__":
    main()
