"""Pure policy checks and Git evidence validation. No provider, network or deployment code."""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

LENSES = {"authentication", "secrets", "security", "privacy", "irreversible", "architecture", "live"}
SHA = re.compile("[0-9a-f]{40}")


def require(ok, why):
    if not ok:
        raise ValueError(why)


def git(*args):
    return subprocess.check_output(["git", *args])


def lines(*args):
    return git(*args).decode().splitlines()


def paths(a, b):
    return git("diff", "--no-renames", "--name-only", "-z", a, b).decode().strip("\0").split("\0")


def scan(name, content):
    require(not re.search(r"(^|/)(\.secrets|\.env|\.dev\.vars)([./]|$)|\.(key|pem)$", name, re.I),
            "sensitive file name")
    require(b"\x00" not in content and not re.search(
        rb"-----BEGIN [A-Z ]*PRIVATE KEY-----|gh[pousr]_[A-Za-z0-9]{30,}|AKIA[A-Z0-9]{16}|"
        rb"(?i:\b(?:api_key|password|access_token)[\x22\x27]?\s*[:=]\s*['\"]?[a-zA-Z0-9_/-]{12,})", content),
        "binary or suspected secret")


def inspect_order(ref, name, base):
    require(all(SHA.fullmatch(v) for v in [ref, base]), "immutable SHA required")
    require(re.fullmatch(r"[A-Z]+-[0-9]{3,}", name), "bad ID")
    p = f"workflow/work-orders/{name}.json"
    require(lines("show", "-s", "--format=%P", ref) == [base] and paths(base, ref) == [p],
            "order must be the sole change from reviewed base")
    require(not git("ls-tree", base, "--", p), "order already exists")
    require(git("ls-tree",ref,"--",p).startswith(b"100644 "), "ordinary order only")
    raw = git("show", ref+":"+p)
    scan(p, raw)
    o = json.loads(raw)
    cfg = json.loads(git("show", base+":taskforce.json"))
    require(o["id"] == name and o["tier"] in ("QUICK","STANDARD","CRITICAL"), "identity or tier")
    require(isinstance(o["goal"], str) and o["goal"].strip(), "missing purpose")
    for field in ("criteria", "scope", "risks"):
        v = o[field]
        require(isinstance(v,list) and all(isinstance(s,str) and s.strip() for s in v)
                and len(set(v)) == len(v) and (field == "risks" or v), "bad "+field)
    require(all(re.fullmatch(r"[a-zA-Z0-9_.-]+(?:/[a-zA-Z0-9_.-]+)*", s)
                and not set(s.split("/")) & {".", "..", ".git"} for s in o["scope"]), "unsafe scope")
    require(set(o["risks"]) <= LENSES, "unknown risk")
    sensitive = any(k.lower() in p.lower() for p in o["scope"] for k in cfg["sensitive"])
    if sensitive or o["risks"] or o["tier"] == "CRITICAL":
        require(o["tier"] == "CRITICAL" and o["risks"] and o.get("rollback","").strip(), "critical review")
    if o["tier"] == "QUICK":
        require(len(o["scope"]) == 1 and re.fullmatch(r"docs/[A-Za-z0-9_-]+\.md",o["scope"][0]), "quick scope")
    return dict(o, digest=sha256(raw).hexdigest())


def authorize(o, receipt, pending, active):
    # The caller authenticates the human. JSON alone cannot prove identity.
    require(type(pending) is int and 0 <= pending < 3 and type(active) is int and 0 <= active < 3, "capacity")
    require(receipt.get("digest") == o["digest"] and receipt.get("owner") == "project owner"
            and receipt.get("answeredAt") and receipt.get("run")
            and receipt.get("quote") in ("go", "go — "+o["id"]+" only"), "missing explicit approval")
    if o["tier"] == "CRITICAL":
        require(receipt.get("rollbackEvidence","").strip(), "prove rollback first")


def candidate(o, order, sha):
    require(SHA.fullmatch(sha) and sha != order, "bad candidate")
    git("merge-base", "--is-ancestor", order, sha)
    require(not git("rev-list","--merges",order+".."+sha), "no merges")
    changed = paths(order,sha)
    require(set(changed) <= set(o["scope"]), "scope drift")
    for commit in lines("rev-list", order+".."+sha):
        for p in paths(commit+"^", commit):
            require(p in o["scope"], "intermediate scope drift")
            entry = git("ls-tree",commit,"--",p)
            require(entry.startswith((b"100644 ",b"100755 ")), "no links, deletions or submodules")
            scan(p,b"")
            scan(p,git("show",commit+":"+p))
    if o["tier"] == "QUICK":
        p = changed[0]
        require(git("ls-tree",order,"--",p).startswith(b"100644 ") and
                git("ls-tree",sha,"--",p).startswith(b"100644 "), "ordinary prose only")
        delta = lines("diff","--unified=0",order,sha,"--",p)
        edits = [line for line in delta[4:] if line.startswith(("+","-"))]
        require(len(edits) == 2 and all(re.fullmatch(r"[+-][A-Za-z .,!?'-]{1,120}",l)
                                        for l in edits), "requires standard review")


def history(order,sha,r):
    commits = lines("rev-list","--reverse",order+".."+sha)
    require(len(commits)==r["attempt"],"one commit per attempt")
    require([f["verification"]["candidate"] for f in r.get("failures",[])] == commits[:-1],
            "failure evidence must follow the actual commit chain")


def identity(value):
    require(isinstance(value,str) and value.strip() and value==value.strip(),"invalid session ID")
    return value.casefold()


def report(o, sha, r):
    require(r["candidate"] == sha and r["verdict"] == "PASS" and
            r["summary"].strip() and r["tests"].strip(), "record incomplete")
    require(type(r["attempt"]) is int and 1 <= r["attempt"] <= 3, "attempt limit")
    require(r.get("testsPassed") is True,"test result absent or failed")
    failures = r.get("failures",[])
    require(len(failures)==r["attempt"]-1,"missing failure evidence")
    for failure in failures:
        v=failure["verification"]
        require(SHA.fullmatch(v["candidate"]) and (v["verdict"]=="FAIL" or any(
            x["status"]=="FAIL" for x in failure["reviews"])), "prior attempt lacks failure")
        checks = v.get("checks", [])
        require(v.get("raw","").strip() or (checks and all(
            c["evidence"].strip() for c in checks)), "empty failure evidence")
    if o["tier"] == "QUICK":
        require(r["attempt"]==1,"reclassify nontrivial changes")
        return
    actors=[identity(pair[key]) for pair in [*failures,r] for key in ("builder","verifier")]
    require(len(set(actors))==len(actors),"self-check or reused agent")
    for pair in failures:
        v=pair["verification"]
        require([c["criterion"] for c in v["checks"]]==o["criteria"] and
                all(c["status"] in ("PASS","FAIL") for c in v["checks"]) and
                v["tests"].strip() and v["summary"].strip(),"incomplete prior verification")
    require([c["criterion"] for c in r["checks"]] == o["criteria"] and
            all(c["status"] == "PASS" and c["evidence"].strip() for c in r["checks"]), "incomplete verdict")
    require(sorted(c["lens"] for c in r["reviews"]) == sorted(o["risks"]), "missing lens")
    require(len({identity(rev["reviewer"]) for rev in r["reviews"]})==len(r["reviews"]), "reuse across lenses")
    for rev in r["reviews"]:
        require(rev["candidate"] == sha and rev["status"] == "PASS" and rev["evidence"].strip()
                and identity(rev["reviewer"]) not in (identity(r["builder"]),identity(r["verifier"])), "review blocked")


def ci(base, head):
    require(SHA.fullmatch(base) and SHA.fullmatch(head), "CI pins")
    commits = lines("rev-list","--reverse",base+".."+head)
    require(len(commits) >= 3, "order, candidate and report commits required")
    order, sha = commits[0], commits[-2]
    require(lines("show","-s","--format=%P",head)==[sha], "report must follow candidate")
    name = Path(paths(base,order)[0]).stem
    o = inspect_order(order,name,base)
    candidate(o,order,sha)
    path = "workflow/reports/"+name+".json"
    require(paths(sha,head) == [path], "last commit must only add report")
    require(not git("ls-tree",sha,"--",path) and git("ls-tree",head,"--",path).startswith(b"100644 "),
            "new ordinary report only")
    blob = git("show",head+":"+path)
    scan(path,blob)
    r = json.loads(blob)
    require(r["approval"]["order"]==order,"wrong approved order")
    authorize(o,r["approval"],r["pendingAtStart"],r["activeAtStart"])
    history(order,sha,r)
    report(o,sha,r)
    print("Record consistent for",sha)


if __name__ == "__main__":
    ci(*sys.argv[1:])
