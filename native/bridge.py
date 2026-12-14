"""Fixed Git operations and Linux test isolation for local STANDARD Python work."""
import json
from hashlib import sha256
import os
from pathlib import Path
import re
import subprocess as sp
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parent))
import gate
import record
import lanes
from gate import git,lines,require

def common_dir():
    return Path(lanes.git("rev-parse","--path-format=absolute","--git-common-dir").decode().removesuffix("\n"))

def worktrees():
    rows=lanes.git("worktree","list","--porcelain","-z").decode().strip("\0").split("\0\0")
    result={}
    for raw in rows:
        entry=dict(x.split(" ",1) for x in raw.split("\0") if " " in x)
        require(entry["worktree"] not in result,"duplicate worktree")
        result[entry["worktree"]]=entry["HEAD"]
    # Git may silently omit inaccessible administrative directories, even on exit 0.
    admin=common_dir()/"worktrees"
    try:
        require(not admin.is_symlink(),"ambiguous worktree inventory")
        linked=set()
        if admin.exists():
            for entry in admin.iterdir():
                pointer=entry/"gitdir"
                require(not entry.is_symlink() and not pointer.is_symlink() and pointer.is_file(),
                        "ambiguous worktree inventory")
                target=Path(pointer.read_text().removesuffix("\n"))
                require(target.is_absolute() and target.name==".git" and str(target.parent) not in linked,
                        "invalid worktree inventory")
                linked.add(str(target.parent))
    except OSError:
        raise ValueError("unreadable worktree inventory") from None
    require(linked < result.keys() and len(result)==1+len(linked) and str(Path.cwd()) in result,
            "incomplete worktree inventory")
    return result

def confirm(before,sha,done):
    now=worktrees()
    added=now.keys()-before.keys()
    require(len(added)==1 and before.items()<=now.items(),"reconcile worktrees")
    path=added.pop()
    require(path not in done and now[path]==sha and lanes.clean(path,sha),
            "wrong or dirty checkout")
    return path

def refs(prefix):
    raw=lanes.git("for-each-ref","--format=%(refname) %(objectname)",prefix)
    found=dict(row.split() for row in raw.decode().splitlines())
    # Packed refs need not have loose files. Every loose ref must be accounted for.
    common=common_dir()
    def check(path):
        require(not path.is_symlink(),"ambiguous ref path")
        if path.is_dir():
            for child in path.iterdir():
                check(child)
        else:
            require(path.is_file() and os.access(path,os.R_OK)
                    and str(path.relative_to(common)) in found,"incomplete ref inventory")
    root=common/prefix
    try:
        if root.exists() or root.is_symlink():
            check(root)
    except OSError:
        raise ValueError("unreadable ref inventory") from None
    return found

def capacity(active,claim):
    # A previous reservation can be waiting for its checkout after an interruption.
    other_claims=refs("refs/taskforce/attempt")
    other_candidates=refs("refs/taskforce/candidate")
    outstanding=sum(not key.startswith(claim) and key.replace("/attempt/","/candidate/") not in other_candidates
                    for key in other_claims)
    require(0<=active<3,"capacity")
    require(active+outstanding<3,"pending claims occupy capacity")
    return active+outstanding

def pin(cfg):
    require(str(Path.cwd())==cfg["project"] and not git("remote").strip(),"wrong project or remote")
    require(lines("rev-parse","refs/heads/main")==[cfg["base"]],"base moved")
    order=gate.inspect_order(cfg["order"],cfg["id"],cfg["base"])
    require(order["tier"]=="STANDARD" and not order["risks"],"supervised handling required")
    require(0<len(order["scope"])<=4 and all(re.fullmatch(r"src/(?:[A-Za-z0-9_]+/)*[A-Za-z0-9_]+\.py",p)
            for p in order["scope"]),"only small Python source changes")
    require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ,.'()-]{1,63}",order["title"]),"short feature title required")
    roles=json.loads(git("show",cfg["base"]+":profiles.json"))
    models=[]
    for role in ("Builder","Independent verifier"):
        model=roles["profiles"][role]
        require(model and set(model)=={"instanceId","model"} and model in roles["authorized"] and
                all(isinstance(v,str) and v.strip() for v in model.values()),"unauthorized role")
        models.append(model)
    return order,models

def inputs(sha):
    # Only the reviewed source/test trees enter the execution sandbox and model context.
    sources={}
    total=0
    for row in git("ls-tree","-rz",sha,"--","src","tests").split(b"\0"):
        if not row:
            continue
        meta,name=row.split(b"\t",1)
        p=name.decode()
        require(meta.startswith(b"100644 blob ") and
                re.fullmatch(r"(src|tests)/(?:[A-Za-z0-9_]+/)*[A-Za-z0-9_]+\.py",p),"unsupported fixture")
        oid=meta.split()[2]
        total+=int(git("cat-file","-s",oid))
        require(total<=48000,"too large for scoped review")
        data=git("cat-file","blob",oid)
        gate.scan(p,data)
        sources[p]=data.decode()
    require(any(p.startswith("tests/test_") for p in sources),"missing baseline acceptance tests")
    return sources

def suite(sha):
    with tempfile.TemporaryDirectory() as d:
        for name,value in inputs(sha).items():
            target=Path(d)/name
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_text(value)
        cmd=["/usr/bin/bwrap","--unshare-all","--new-session","--die-with-parent","--cap-drop","ALL",
             "--clearenv","--setenv","PATH","/usr/bin:/bin","--setenv","HOME","/tmp",
             "--ro-bind","/usr/bin","/usr/bin","--ro-bind","/usr/lib","/usr/lib",
             "--ro-bind","/usr/lib64","/usr/lib64","--symlink","usr/bin","bin",
             "--symlink","usr/lib","lib","--symlink","usr/lib64","lib64",
             "--proc","/proc","--dev","/dev","--tmpfs","/tmp","--ro-bind",d,"/work","--chdir","/work",
             "/usr/bin/prlimit","--cpu=20","--as=536870912","--fsize=65536","--nproc=64","--",
             "/usr/bin/python3","-B","-m","unittest","discover","-s","tests","-v"]
        with tempfile.TemporaryFile() as log:
            p=sp.run(cmd,stdout=log,stderr=log,env={"PATH":"/usr/bin:/bin"},timeout=30)
            log.seek(0)
            output=log.read(12001)
        require(len(output)<=12000 and re.search(rb"Ran [1-9][0-9]* tests? in ",output),"incomplete suite")
        gate.scan("test-output",output)
        require(not re.search(rb"(skipped|expected failures|unexpected successes)=\d+",output),
                "skipped or incomplete tests")
        passed=p.returncode==0 and output.rstrip().endswith(b"\nOK")
        require(passed or (p.returncode==1 and b"FAILED (" in output),"unknown or skipped tests")
        return {"tests":output.decode(),"testsPassed":passed,"candidate":sha}

def publish(order,parent,changes,stamp,ref):
    require(0<len(changes)<=len(order["scope"]) and len({x["path"] for x in changes})==len(changes),"proposal")
    with tempfile.TemporaryDirectory() as d:
        env=dict(os.environ,GIT_INDEX_FILE=d+"/index",GIT_AUTHOR_DATE=stamp,GIT_COMMITTER_DATE=stamp)
        def run(*args,data=None):
            return sp.check_output(["git",*args],env=env,input=data).decode().strip()
        run("read-tree",parent)
        for edit in changes:
            path=edit["path"]
            data=edit["content"].encode()
            require(path in order["scope"] and 0<len(data)<=24000,"scope or size")
            gate.scan(path,data)
            blob=run("hash-object","-w","--stdin",data=data)
            run("update-index","--add","--cacheinfo","100644",blob,path)
        tree=run("write-tree")
        require(tree!=run("rev-parse",parent+"^{tree}"),"empty candidate")
        sha=run("commit-tree",tree,"-p",parent,"-m",order["id"]+" "+order["title"])
    inputs(sha)
    if refs(ref).get(ref)!=sha:
        git("update-ref",ref,sha,"0"*40)
    return sha

def attest(cfg,order,sha,receipt):
    root=cfg["order"]
    gate.candidate(order,root,sha)
    chain=lines("rev-list","--reverse",root+".."+sha)
    require(receipt["candidate"]==sha and 1<=len(chain)<=3,"wrong test candidate or chain")
    parents=[root]+chain[:-1]
    for kind,values in (("attempt",parents),("candidate",chain)):
        prefix="refs/taskforce/"+kind+"/"+root+"/"
        require(refs(prefix)=={prefix+str(i):v for i,v in enumerate(values,1)},"claim history changed")
    commits=[]
    for oid,parent in zip([root]+chain,[cfg["base"]]+parents,strict=True):
        require(lines("show","-s","--format=%P",oid)==[parent],"wrong parent")
        commits.append(dict(commit=oid,parent=parent,tree=lines("rev-parse",oid+"^{tree}")[0]))
    diff=git("diff","--no-color","--no-renames","--no-ext-diff","--no-textconv","--full-index",root,sha)
    files=inputs(sha)
    proof=dict(order=root,digest=order["digest"],candidate=sha,commits=commits,paths=gate.paths(root,sha),
               blobs={p:lines("rev-parse",sha+":"+p)[0] for p in files},
               diffSHA256=sha256(diff).hexdigest(),testsSHA256=sha256(receipt["tests"].encode()).hexdigest(),
               runner="python3 -B -m unittest discover -s tests -v, read-only exact blobs, isolated bwrap")
    return dict(receipt={**receipt,"proof":proof},diff=diff.decode(),files=files)

def reconcile(cfg,order,models,claims,commits,review):
    state=cfg["recovery"]
    history=state["history"]
    require(state["order"]==order and state["models"]==models and 1<=len(history)<=3
            and len(claims)==len(commits)==len(history) and not refs(review),"stale recovery")
    parent=cfg["order"]
    for n,item in enumerate(history,1):
        sha=item["verification"]["candidate"]
        require(claims["refs/taskforce/attempt/"+cfg["order"]+"/"+str(n)]==parent
                and commits["refs/taskforce/candidate/"+cfg["order"]+"/"+str(n)]==sha
                and lines("show","-s","--format=%P",sha)==[parent],"recovery chain changed")
        parent=sha
    gate.candidate(order,cfg["order"],parent)
    return parent

def operation(cfg,r):
    order,models=pin(cfg)
    root=cfg["order"]
    claim="refs/taskforce/attempt/"+root+"/"
    cand="refs/taskforce/candidate/"+root+"/"
    review="refs/heads/review/"+order["id"]
    claims,commits=refs(claim),refs(cand)
    op=r["op"]
    state=cfg.get("recovery")
    done=state["done"] if state and op=="inspect" else r.get("done",{})
    if state:
        require(state["done"].items()<=done.items(),"missing prior checkouts")
    current=worktrees()
    require(done.items()<=current.items() and all(lanes.clean(p,done[p]) for p in done),"checkouts changed")
    idle=lanes.idle(cfg,current,done)
    require(current==worktrees(),"worktree inventory changed")
    active=len(current)-1-len(done)-len(idle)
    if op in ("candidate","checked"):
        # The just-completed checkout counts only after its head and worktree check.
        path=confirm(r["before"],r["parent"] if op=="candidate" else r["candidate"],done)
        active-=1
    active=capacity(active,claim)
    if op=="inspect":
        if state:
            reconcile(cfg,order,models,claims,commits,review)
        else:
            require(not (claims or commits or refs(review)),"reconcile prior activity")
        inputs(root)
        context={}
        for p in ["PROJECT.md","workflow/STATE.md","workflow/decisions.md","workflow/agents/builder.md","workflow/agents/verifier.md"]:
            data=git("show",root+":"+p)
            gate.scan(p,data)
            context[p]=data.decode()
        return dict(order=order,models=models,active=active,context=context,recovery=state)
    a=r["approval"]
    gate.authorize(order,a,0,active)
    require(a["digest"]==order["digest"],"order changed")
    require(a["order"]==root and a["run"]==r["run"],"receipt mismatch")
    n,parent=r["attempt"],r["parent"]
    require(type(n) is int and 1<=n<=3,"attempt limit")
    previous=root
    for i in range(1,n):
        sha=commits[cand+str(i)]
        require(claims[claim+str(i)]==previous and lines("show","-s","--format=%P",sha)==[previous],"broken chain")
        previous=sha
    require(previous==parent and len(claims)==n-1+(op!="reserve"),"ambiguous claim")
    if op=="reserve":
        require(len(commits)==n-1 and not refs(review),"already started")
        if state:
            require(n>len(state["history"]),"attempt already claimed")
        if n>1:
            v=r["previous"]
            require(v["candidate"]==parent and v["verdict"]=="FAIL","missing rejection")
        git("update-ref",claim+str(n),parent,"0"*40)
        return dict(before=current,files=inputs(parent))
    require(claims[claim+str(n)]==parent,"wrong lease")
    ref=cand+str(n)
    if op=="recheck":
        require(state and n==len(state["history"]),"invalid recovery")
        sha=reconcile(cfg,order,models,claims,commits,review)
        return dict(before=current,**attest(cfg,order,sha,suite(sha)))
    if op=="candidate":
        require(len(commits)==n-1 or (len(commits)==n and ref in commits),"unexpected refs")
        sha=publish(order,parent,r["changes"],r["stamp"],ref)
        gate.candidate(order,root,sha)
        return dict(checkout=path,before=current,**attest(cfg,order,sha,suite(sha)))
    require(op=="checked" and len(commits)==n and commits[ref]==r["candidate"],"wrong candidate")
    sha=commits[ref]
    gate.candidate(order,root,sha)
    report=r["report"]
    require(report["approval"]==a and report["attempt"]==n and report["candidate"]==sha,"report mismatch")
    require(report["proof"]==attest(cfg,order,sha,report)["receipt"]["proof"],"proof mismatch")
    if report["verdict"]=="FAIL":
        return dict(checkout=path)
    gate.history(root,sha,report)
    return dict(checkout=path,head=record.record(order,report,sha))

if __name__=="__main__":
    binding=json.loads(Path(__file__).with_name("binding.json").read_text())
    print(json.dumps(operation(binding,json.load(sys.stdin))))
