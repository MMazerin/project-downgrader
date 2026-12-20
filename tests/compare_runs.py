"""Comparer deux conversions du même inventaire / Compare two runs of the same inventory."""
import json
import sys
from pathlib import Path


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def audit(folder):
    transit = folder / "Transit"
    report = read(folder / "Bilan-Report.json")
    packages = report["packages"]
    if report["failure"] or report["counts"]["unverified"]:
        raise ValueError(f"Conversion incomplète / Incomplete run · {folder}")
    rows = {r["file"]: r["status"] for r in packages}
    if (len(rows) != len(packages) or len(rows) != report["counts"]["total"]
            or sorted(rows) != sorted(read(transit / "inventory.json"))):
        raise ValueError(f"Inventaire incohérent / Inventory mismatch · {folder}")
    verified = {k.rsplit(".", 1)[0] for k, s in rows.items() if s in ("partial", "reloaded")}
    if verified != set(read(transit / "verify.json")):
        raise ValueError(f"Relecture incohérente / Reload mismatch · {folder}")
    graphs = {}
    if (transit / "logic.json").exists():
        for row in read(transit / "logic.json"):
            if row["path"] in verified:
                members = {"function/" + name for name in row["functions"][::3]}
                members.update("event/" + str(i) for i, graph in enumerate(row["graphs"]) if graph.strip())
                graphs[row["path"]] = members
    print(folder.name, report["counts"], "Graphes compilés / Compiled Blueprints", len(graphs))
    return set(rows), verified, graphs


def compare(before, after):
    inventory, loaded, graphs = audit(before)
    other, current, logic = audit(after)
    if inventory != other:
        raise ValueError("Inventaires différents / Different inventories")
    lost = loaded - current
    for name in sorted(lost):
        print("Fichier perdu / Lost asset", name)
    for name, previous in graphs.items():
        missing = previous - logic.get(name, set())
        if name not in logic or missing:
            print("Logique réduite / Reduced logic", name, sorted(missing))
            lost.add(name)
    print("Nouveaux fichiers relus / Newly reloaded assets", len(current - loaded))
    return int(bool(lost))


if __name__ == "__main__":
    sys.exit(compare(Path(sys.argv[1]), Path(sys.argv[2])))
