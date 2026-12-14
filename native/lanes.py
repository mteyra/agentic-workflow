"""Read-only admission evidence. T3 owns runs, threads and leases. Git owns checkouts."""
from collections import Counter
import json
import os
import stat
from pathlib import Path
import re
import subprocess as sp


def git(*args):
    """Read lane evidence directly. Git can warn about omitted paths and exit zero."""
    result=sp.run(["git","--no-optional-locks","-c","core.fsmonitor=false",
                   "-c","core.untrackedCache=false",*args],capture_output=True,check=True)
    if result.stderr:
        raise ValueError("incomplete Git lane evidence")
    return result.stdout


def read(cfg,*args):
    return json.loads(sp.check_output([cfg["cli"],*args,"--base-dir",cfg["home"],"--json"],
                                      timeout=12,stderr=sp.PIPE))


def checkout(result):
    # v0.1.16 may clip a large JSON string. Only the leading checkout is needed.
    if result.startswith('"'):
        prefix,sep,_=result.partition(r', \"before\": ')
        if not sep:
            return None
        result=json.loads(prefix+'}"')
    return json.loads(result)["checkout"]


def terminal(j,owner,order,refs):
    """Only already checked pairs from a terminal native journal can qualify."""
    run=j["run"]
    steps={s["name"]:s for s in j["steps"] if s["status"]=="completed"}
    if (run["runId"]!=owner or run["status"] not in ("completed","stopped")
            or steps.get("assign",{}).get("result")!=owner):
        return
    for i in range(1,4):
        suffix="-"+str(i)
        if "checked"+suffix not in steps or "candidate"+suffix not in steps:
            continue
        parent=refs.get("refs/taskforce/attempt/"+order+"/"+str(i))
        sha=refs.get("refs/taskforce/candidate/"+order+"/"+str(i))
        v=steps["verify"+suffix]
        expected=order if i==1 else refs.get("refs/taskforce/candidate/"+order+"/"+str(i-1))
        if not parent or parent!=expected or not sha or v["result"]["candidate"]!=sha:
            continue
        yield checkout(steps["candidate"+suffix]["result"]),parent,steps["build"+suffix]["threadId"],i,sha
        yield checkout(steps["checked"+suffix]["result"]),sha,v["threadId"],i,sha


def history(cfg,refs,query=read):
    """Only historical claims with a matching owner, terminal run and actor qualify."""
    roots={ref.split("/")[3] for ref in refs if re.fullmatch("refs/taskforce/candidate/[a-f0-9]{40}/[123]",ref)}
    roots.discard(cfg["order"])
    if not roots:
        return {}
    known={}
    threads={}
    paths=Counter()
    def inventory():
        rows=query(cfg,"thread","list","--project",cfg["project"])
        if len({r["threadId"] for r in rows})!=len(rows):
            raise ValueError("ambiguous thread inventory")
        # Titles, item counts and message timestamps can change as the Architect reports progress.
        keys=("threadId","projectId","status","latestRunId","pendingBackgroundTasks",
              "waitingForInput","blockedOnThreadWait")
        return sorted(({k:r.get(k) for k in keys} for r in rows),key=lambda r:r["threadId"])
    rows=inventory()
    for row in rows:
        actor=row["threadId"]
        t=query(cfg,"thread","show",actor,"--messages","0")["thread"]
        if actor!=t["threadId"] or row.get("projectId")!=t.get("projectId"):
            raise ValueError("ambiguous thread inventory")
        # Multiple spellings, trailing slashes and symlinks can refer to one checkout.
        if t["worktreePath"]:
            paths[str(Path(t["worktreePath"]).resolve())]+=1
        if (row["status"]==t["status"]=="completed" and row["pendingBackgroundTasks"]==[]
                and row["waitingForInput"] is False and row["blockedOnThreadWait"] is False
                and row["latestRunId"]==t["latestRunId"] and t["runCount"]==1
                and t["activeRunId"] is None and t["pendingRequestCount"]==0):
            threads[actor]=t
    for entry in query(cfg,"workflow","store","list","taskforce:"):
        order=entry["key"].removeprefix("taskforce:")
        if order not in roots:
            continue
        owner=entry["value"]
        j=query(cfg,"workflow","show",owner)
        if not re.fullmatch("tf-"+re.escape(Path(cfg["project"]).name)+r"-[a-z]+-[0-9]{3,}(?:-recovery)?",
                            j["run"]["workflow"]):
            continue
        for path,sha,actor,attempt,candidate in terminal(j,owner,order,refs):
            if not path or not actor or not Path(path).is_dir():
                continue
            t=threads.get(actor)
            if t and t["worktreePath"]==path and paths[path]==1 and t["branch"] and t["latestRunId"]:
                if path in known:
                    raise ValueError("ambiguous historical checkout")
                known[path]=dict(sha=sha,actor=actor,run=t["latestRunId"],branch=t["branch"],
                                 owner=owner,order=order,attempt=attempt,candidate=candidate)
    if inventory()!=rows:
        raise ValueError("thread inventory changed")
    return known


def matches_tree(path,sha):
    """Match names and types before status. Never descend into an unexpected entry."""
    directories={b"":{}}
    for row in git("ls-tree","-rtz","--full-tree",sha).split(b"\0"):
        if not row:
            continue
        meta,name=row.split(b"\t",1)
        mode=meta.split()[0]
        parent,_,leaf=name.rpartition(b"/")
        if (mode not in (b"040000",b"100644",b"100755") or parent not in directories
                or leaf in (b"",b".",b"..",b".git") or leaf in directories[parent]):
            return False
        directories[parent][leaf]=mode
        if mode==b"040000":
            directories[name]={}

    def visit(base,name,parent_fd=None):
        fd=os.open(name,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=parent_fd)
        try:
            expected=directories[base]
            actual={os.fsencode(n) for n in os.listdir(fd)}
            if not base:
                # The root administration entry is separately verified by clean().
                actual.remove(b".git")
            if actual!=expected.keys():
                return False
            for leaf,mode in expected.items():
                entry=os.stat(leaf,dir_fd=fd,follow_symlinks=False)
                if mode==b"040000":
                    child=base+b"/"+leaf if base else leaf
                    if not stat.S_ISDIR(entry.st_mode) or not visit(child,leaf,fd):
                        return False
                elif (not stat.S_ISREG(entry.st_mode) or entry.st_nlink!=1
                      or not os.access(leaf,os.R_OK,dir_fd=fd,follow_symlinks=False)
                      or bool(entry.st_mode & stat.S_IXUSR)!=(mode==b"100755")):
                    return False
            return True
        finally:
            os.close(fd)
    try:
        return visit(b"",path)
    except (OSError,KeyError):
        return False


def clean(path,sha,branch=None):
    """Check the linked checkout and its shared branch without changing either."""
    root=Path(path)
    if root.resolve()!=root:
        return False
    common=Path(git("rev-parse","--path-format=absolute","--git-common-dir").decode().removesuffix("\n"))
    pointer=root/".git"
    if pointer==common:
        if pointer.is_symlink() or not pointer.is_dir():
            return False
        admin=common
    else:
        # Only the standard, reciprocal Git link for this exact checkout is exempt.
        info=pointer.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or info.st_size>4096:
            return False
        target=pointer.read_bytes()
        admin=Path(os.fsdecode(target.removeprefix(b"gitdir: ").removesuffix(b"\n")))
        if (admin.parent!=common/"worktrees" or admin.resolve()!=admin
                or target!=b"gitdir: "+os.fsencode(admin)+b"\n"
                or (admin/"gitdir").is_symlink() or not (admin/"gitdir").is_file()
                or (admin/"gitdir").read_bytes()!=os.fsencode(pointer)+b"\n"):
            return False
    def local(*args):
        return git("-C",path,*args).decode().removesuffix("\n")
    actual=local("branch","--show-current")
    if branch is not None and actual!=branch:
        return False
    markers=("locked","MERGE_HEAD","CHERRY_PICK_HEAD","rebase-apply","rebase-merge",
             "sequencer","BISECT_LOG","REVERT_HEAD")
    def busy():
        # glob suppresses directory read errors. Search permission alone cannot
        # establish that there are no locks in the worktree administration area.
        try:
            if any(p.name.endswith(".lock") or p.name in markers for p in admin.iterdir()):
                return True
            locks=[Path(common)/"packed-refs.lock"]
            if actual:
                locks.append(Path(common)/"refs/heads"/(actual+".lock"))
            for lock in locks:
                try:
                    lock.lstat()
                except FileNotFoundError:
                    continue
                return True
            return False
        except OSError:
            return True
    return (not busy() and local("rev-parse","--show-toplevel")==path
            and local("rev-parse","--absolute-git-dir")==str(admin)
            and local("rev-parse","--path-format=absolute","--git-common-dir")==str(common)
            and local("rev-parse","HEAD")==sha
            and matches_tree(path,sha)
            and all(not row or row[:1]==b"H" for row in git("-C",path,"ls-files","-v","-z").split(b"\0"))
            and not git("-C",path,"status","--porcelain","--ignored","--untracked-files=all")
            and not busy())


def idle(cfg,current,done,query=read):
    """Refresh live activity and Git state at every boundary, including reservation."""
    possible={p:h for p,h in cfg.get("history",{}).items() if p!=cfg["project"] and p not in done
              and current.get(p)==h["sha"]}
    if not possible:
        return set()
    refs=dict(line.split() for line in git("for-each-ref","--format=%(refname) %(objectname)",
                                          "refs/taskforce").decode().splitlines())
    live=history(cfg,refs,query)
    result=set()
    for path,h in possible.items():
        if live.get(path)!=h or Path(path).resolve()!=Path(path):
            continue
        suffix=h["order"]+"/"+str(h["attempt"])
        parent=git("rev-parse","refs/taskforce/attempt/"+suffix).decode().strip()
        candidate=git("rev-parse","refs/taskforce/candidate/"+suffix).decode().strip()
        if candidate!=h["candidate"] or git("show","-s","--format=%P",candidate).decode().strip()!=parent:
            continue
        if clean(path,h["sha"],h["branch"]):
            result.add(path)
    return result
