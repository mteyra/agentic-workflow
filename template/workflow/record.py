"""Create a review ref with a single report blob. Never advance the checked-out branch."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
from gate import git, lines, paths, report, scan, require


def record(o, r, candidate):
    report(o,candidate,r)
    path = "workflow/reports/"+o["id"]+".json"
    data = (json.dumps(r,sort_keys=True,indent=2,ensure_ascii=False)+"\n").encode()
    scan(path,data)
    require(not git("ls-tree", candidate, "--", path), "previous report exists")
    ref = "refs/heads/review/"+o["id"]
    if git("for-each-ref","--format=%(refname)",ref).strip():
        head = lines("rev-parse","--verify",ref)[0]
        require(lines("show","-s","--format=%P",head)==[candidate] and paths(candidate,head)==[path]
                and git("ls-tree",head,"--",path).startswith(b"100644 ")
                and git("show",head+":"+path)==data, "review ref conflicts with expected record")
        return head
    with tempfile.TemporaryDirectory() as d:
        env = dict(os.environ,GIT_INDEX_FILE=str(Path(d)/"index"))

        def index(*args,input=None):
            return subprocess.check_output(["git",*args],env=env,input=input).decode().strip()

        blob = index("hash-object","-w","--stdin",input=data)
        index("read-tree",candidate)
        index("update-index","--add","--cacheinfo","100644",blob,path)
        head = index("commit-tree",index("write-tree"),"-p",candidate,"-m","Record review evidence for "+o["id"])
        index("update-ref",ref,head,"0"*40)
        return head
