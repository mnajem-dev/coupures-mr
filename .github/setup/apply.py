"""Crée les étiquettes, jalons et issues du plan dans le dépôt GitHub, et invite l'équipe.

Usage : python .github/setup/apply.py <owner>/<repo>
Il faut la commande `gh` connectée. Le script peut être relancé : il saute ce qui existe déjà.
Les noms d'utilisateur GitHub sont dans team.json (laisser vide si inconnu).
"""

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent


def gh(*args, data=None):
    cmd = ["gh", "api", *args]
    if data is not None:
        cmd += ["--input", "-"]
    res = subprocess.run(cmd, input=json.dumps(data) if data is not None else None, capture_output=True, text=True, check=False)
    if res.returncode != 0:
        raise RuntimeError(res.stderr.strip() or res.stdout.strip())
    return json.loads(res.stdout) if res.stdout.strip() else None


def paged(path):
    out, page = [], 1
    while True:
        batch = gh(f"{path}{'&' if '?' in path else '?'}per_page=100&page={page}")
        out += batch
        if len(batch) < 100:
            return out
        page += 1


def main(repo):
    plan = json.loads((HERE / "plan.json").read_text(encoding="utf-8"))
    team = json.loads((HERE / "team.json").read_text(encoding="utf-8"))

    existing = {lb["name"] for lb in paged(f"repos/{repo}/labels")}
    for lb in plan["labels"]:
        if lb["name"] not in existing:
            gh(f"repos/{repo}/labels", "-X", "POST", data=lb)
            print("étiquette", lb["name"])

    ms = {m["title"]: m["number"] for m in paged(f"repos/{repo}/milestones?state=all")}
    for m in plan["milestones"]:
        if m["title"] not in ms:
            ms[m["title"]] = gh(f"repos/{repo}/milestones", "-X", "POST", data=m)["number"]
            print("jalon", m["title"])

    for name, login in team.items():
        if login and name != "Mouhamed":
            try:
                gh(f"repos/{repo}/collaborators/{login}", "-X", "PUT", data={"permission": "push"})
                print("invitation", name, login)
            except RuntimeError as err:
                print("invitation impossible pour", login, ":", err)

    existing_issues = {i["title"]: i for i in paged(f"repos/{repo}/issues?state=all")}
    for it in plan["issues"]:
        login = team.get(it["owner"], "")
        found = existing_issues.get(it["title"])
        if found:
            # Relancer le script après l'acceptation des invitations attribue les tâches restées sans responsable.
            if login and not found["assignees"]:
                try:
                    res = gh(f"repos/{repo}/issues/{found['number']}/assignees", "-X", "POST", data={"assignees": [login]})
                    if any(a["login"].lower() == login.lower() for a in res["assignees"]):
                        print("attribuée", it["title"], "→", login)
                    else:
                        print("en attente (invitation pas encore acceptée) :", login, "→", it["title"])
                except RuntimeError as err:
                    print("attribution impossible", it["title"], ":", err)
            continue
        body = f"**Responsable :** {it['owner']}\n\n{it['body']}".strip()
        payload = {"title": it["title"], "body": body, "labels": it["labels"], "milestone": ms[it["milestone"]]}
        try:
            gh(f"repos/{repo}/issues", "-X", "POST", data={**payload, **({"assignees": [login]} if login else {})})
        except RuntimeError:
            # Une invitation pas encore acceptée empêche l'assignation : on crée sans assigner.
            gh(f"repos/{repo}/issues", "-X", "POST", data=payload)
        print("issue", it["title"])


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
