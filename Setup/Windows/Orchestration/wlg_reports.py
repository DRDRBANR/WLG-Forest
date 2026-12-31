"""Local WLG profile only. No polling, network, Git, process or Unreal operations."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
LOCAL = ROOT / "Local/Orchestration"


def check(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate(report, card, role, binding, slug):
    check(report["project"] == slug and report["task"] == card["id"], "Wrong task or project")
    check(report["role"] == role == card["owner"] and report["node"] == card["machine"] == binding["node"],
          "Wrong role or node")
    check(report["state"] in ("ready", "blocked"), "Unknown result")
    check(isinstance(report["handoff"], str) and report["handoff"].strip(), "Missing handoff")
    for key in ("checks", "limits"):
        check(isinstance(report[key], list) and all(isinstance(s, str) for s in report[key]), key)
    check(report["checks"] or report["state"] == "blocked", "Missing checks")
    check(isinstance(report["files"], list), "Missing file list")
    paths = set()
    for obj in report["files"]:
        rel = obj["path"]
        check(isinstance(rel, str) and not re.search(r'[\\:\x00-\x1f]', rel)
              and all(p and not p.endswith((" ", ".")) and p.casefold() != ".git" for p in rel.split("/")),
              "Unexpected path")
        key = rel.casefold()
        check(key not in paths and any(key == p or key.startswith(p + "/") for p in card["scope"]),
              "Duplicate or out-of-scope file")
        paths.add(key)
        check(re.fullmatch("[0-9a-f]{64}", obj["sha256"]), "Bad checksum")
        if binding["node"] == "BANRS_LAPTOP":
            path = ROOT / rel
            check(path.resolve() == path and path.is_file() and sha(path) == obj["sha256"],
                  f"Windows file changed or missing: {rel}")
    check(paths or report["state"] == "blocked", "Empty result")


def open_profile():
    # Use the same identity, path checks and transaction lock as the local
    # bootstrap tool. Never write into the primary project or the hub store.
    sys.path.insert(0, str(ROOT.parent / "CoopEngine/tools/bootstrap"))
    import manage
    settings = json.loads((LOCAL / "settings.json").read_bytes())
    slug = settings["slug"]
    check(re.fullmatch(r"prj-[0-9a-f]{16}", slug), "Invalid local project slug")
    path, doc = manage.load(ROOT.parent / "CoopProjects" / slug)
    check(ROOT.name == doc["name"] == "WLG-Forest" and settings["project"] == doc["id"]
          and doc["slug"] == slug, "Wrong WLG profile")
    check({"ORCH", "WIN-01", "MAC-01", "DIALOG-01"} <= set(settings["threads"]),
          "Verify the set of assigned WLG chats")
    return manage, settings, path, doc


def update(manager, db, card):
    card["updated"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    count = db.execute("UPDATE tasks SET body=? WHERE id=?", (manager.encode(card), card["id"])).rowcount
    check(count == 1, "Task disappeared")


def main(args):
    manager, config, path, doc = open_profile()
    with manager.database(path, doc, write=args.action != "status") as db:
        plan = {c["slot"]: c for c in manager.codex_plan(doc, db)}
        check(plan["section"]["id"] == config["section"], "Unexpected section")
        check(set(config["threads"]) == set(plan) - {"section"}, "Check the current WLG roster")
        for role, thread in config["threads"].items():
            check(plan[role]["id"] == thread and plan[role]["section"] == config["section"],
                  f"Verify binding for {role}")
        cards = manager.cards(db)
        if args.action == "status":
            for c in sorted(cards.values(), key=lambda t: t["order"]):
                print(c["order"], c["id"], c["owner"], c["status"], c.get("notes", ""))
            return
        check(args.task in cards and re.fullmatch("WLG-[0-9]{3,6}", args.task), "Unknown WLG card")
        c = cards[args.task]
        if args.action == "prioritize":
            check(c["id"] == "WLG-200" and c["owner"] == "ORCH" and c["status"] == "active",
                  "Only the requested setup has priority")
            for other in cards.values():
                if other["order"] < c["order"]:
                    other["order"] += 1
                    update(manager, db, other)
            c["order"] = 1
        else:
            role = c["owner"]
            check(role in config["threads"], "Unbound role")
            f = LOCAL / "inbox" / (args.task + ".json")
            raw = f.read_bytes()
            check(len(raw) < 65536, "Report too large")
            env = json.loads(raw)
            check(env["source"] == plan[role]["id"] and env["turn"] == config["turns"][args.task],
                  "Wrong thread or assignment")
            report = env["report"]
            validate(report, c, role, plan[role], config["slug"])
            digest = hashlib.sha256(raw).hexdigest()
            if args.action == "receive":
                if c.get("reportDigest") == digest:
                    print("Already received", args.task, digest)
                    return
                check(c["status"] == "active", "Closed or under review")
                c["reportDigest"] = digest
                c["tests"] = " / ".join(report["checks"]) or "pending"
                c["changes"] = ", ".join(sorted(obj["path"] for obj in report["files"]))
                c["notes"] = "Отчёт получен. Нужна проверка ORCH." if report["state"] == "ready" else "Есть препятствие. См. локальный отчёт."
                if report["state"] == "ready":
                    c["status"] = "review"
            else:
                # The local portal displays 'merged' as 'Принято'. This state
                # releases local dependencies only. Never assign a Git SHA.
                check(c["status"] == "review" and report["state"] == "ready" and
                      c["reportDigest"] == args.digest == digest and args.note,
                      "Check the exact reviewed report and supply a local acceptance note")
                check(all(cards[k]["status"] == "merged" for k in c["depends"]), "Dependencies pending")
                c.update(status="merged", notes="Локально, без Git. " + args.note)
            print(args.task, c["status"], digest)
        update(manager, db, c)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("status", "prioritize", "receive", "accept"))
    cli.add_argument("task", nargs="?")
    cli.add_argument("--digest")
    cli.add_argument("--note")
    main(cli.parse_args())
