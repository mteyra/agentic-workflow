"""Create a local native project or apply a reviewed managed-file upgrade."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess as sp
import sys
import tempfile

ROOT=Path(__file__).resolve().parent
LOCK=".taskforce-lock.json"
OWNED={"PROJECT.md","profiles.json","workflow/STATE.md","workflow/decisions.md"}
VERSION="2.0.0"

def digest(data):
    return hashlib.sha256(data).hexdigest()

def verified():
    manifest=json.loads((ROOT/"manifest.json").read_text())
    files={}
    for name,expected in manifest.items():
        path=ROOT/name
        if path.resolve()!=path or not path.is_relative_to(ROOT) or ".." in path.parts:
            raise ValueError("unsafe release path")
        data=path.read_bytes()
        if digest(data)!=expected:
            raise ValueError("release drift in "+name)
        if name.startswith("template/"):
            files[name.removeprefix("template/")]=data
    if json.loads(files["taskforce.json"])["version"]!=VERSION:
        raise ValueError("release version mismatch")
    return files

def git(dest,*args):
    return sp.check_output(["git","-C",dest,*args]).decode().strip()

def canonical(path):
    normalized=Path(os.path.abspath(path))
    if path.resolve()!=normalized or normalized.resolve()!=normalized or path.is_symlink():
        raise ValueError("use a project path without symlinks")
    return normalized

def apply(dest,files,version,upgrade=False,dry=False):
    dest=canonical(dest)
    if dest.resolve()!=dest or dest.exists()!=upgrade:
        raise ValueError("use a new path or explicitly upgrade a managed checkout, without symlinks")
    lock=dest/LOCK
    if lock.is_symlink():
        raise ValueError("unsafe lock")
    prior={}
    if upgrade:
        if not lock.is_file() or git(dest,"rev-parse","--show-toplevel")!=str(dest):
            raise ValueError("unmanaged project. Use a side-by-side comparison")
        branch=git(dest,"branch","--show-current")
        if not branch or branch in ("main","master","baseline") or git(dest,"status","--porcelain"):
            raise ValueError("require a clean dedicated upgrade branch")
        if git(dest,"ls-files","--",LOCK)!=LOCK:
            raise ValueError("lock must be committed")
        old=json.loads(lock.read_bytes())
        if old.get("layout")!="native-v1":
            raise ValueError("unrecognized layout. Compare side by side")
        prior=old["files"]
        def ordinal(tag):
            match=re.fullmatch(r"(\d+)\.(\d+)\.(\d+)(?:-rc\.(\d+))?",tag)
            if not match:
                raise ValueError("unrecognized release lineage")
            return (*map(int,match.groups()[:3]),match[4] is None,int(match[4] or 0))
        if ordinal(version)<ordinal(old["version"]):
            raise ValueError("downgrade requires an explicit migration")
        if set(prior)-set(files):
            raise ValueError("retired paths require explicit migration")
        if version==old["version"] and prior!={k:digest(v) for k,v in files.items()}:
            raise ValueError("different release bytes with same version")
    plan={}
    for name,data in files.items():
        target=dest/name
        if target.resolve()!=target or not target.is_relative_to(dest) or ".." in target.parts:
            raise ValueError("unsafe path "+name)
        if any(p.exists() and not p.is_dir() for p in target.parents):
            raise ValueError("parent conflict "+name)
        if name in prior:
            if not target.is_file() or git(dest,"ls-files","--",name)!=name:
                raise ValueError("missing managed file "+name)
            if prior[name]==digest(data):
                continue  # preserve project edits when the release did not change this path
            if name in OWNED or digest(target.read_bytes())!=prior[name]:
                raise ValueError("manual comparison required for "+name)
        elif target.exists():
            raise ValueError("path collision "+name)
        plan[name]=data
    newlock=(json.dumps(dict(layout="native-v1",version=version,files={k:digest(v) for k,v in files.items()}),
                        sort_keys=True,indent=2)+"\n").encode()
    if not upgrade or lock.read_bytes()!=newlock:
        plan[LOCK]=newlock
    print(("Plan" if dry else "Write"),version,len(plan),"paths",dest)
    if upgrade:
        print(*plan,sep="\n")
    if dry or not plan:
        return
    if not upgrade:
        dest.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            staging=Path(tmp)/"project"
            staging.mkdir()
            git(staging,"init","-q","--template=","-b","main")
            for name,data in plan.items():
                target=staging/name
                target.parent.mkdir(parents=True,exist_ok=True)
                target.write_bytes(data)
            sp.run([sys.executable,"-B","workflow/check.py"],cwd=staging,check=True)
            git(staging,"add","-f","--",*plan)
            git(staging,"commit","-qm","Initialize Taskforce "+version)
            if dest.exists() or dest.is_symlink():
                raise ValueError("destination changed")
            staging.rename(dest)
        return
    # Write only managed paths, never run project scripts or commit on upgrade.
    backups={}
    try:
        for name,data in plan.items():
            path=dest/name
            path.parent.mkdir(parents=True,exist_ok=True)
            backups[path]=path.read_bytes() if path.exists() else None
            with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as tmp:
                tmp.write(data)
            staged=Path(tmp.name)
            staged.chmod(0o644)
            staged.replace(path)
    except BaseException:
        for path,prior_bytes in backups.items():
            if prior_bytes is None:
                path.unlink(missing_ok=True)
            else:
                path.write_bytes(prior_bytes)
        raise

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination",type=Path)
    parser.add_argument("--dry-run",action="store_true")
    parser.add_argument("--upgrade",action="store_true")
    parser.add_argument("--native",action="store_true",help="retained for compatibility, already the default")
    parser.add_argument("--github-plan",metavar="NAME")
    args=parser.parse_args()
    if args.github_plan:
        if not args.dry_run or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*",args.github_plan):
            parser.error("GitHub planning is dry-run only and requires a repository name")
        print("Private publication proposal only",args.github_plan,"See the release README. No remote action.")
        return
    try:
        apply(args.destination,verified(),VERSION,args.upgrade,args.dry_run)
    except ValueError as exc:
        parser.error(str(exc))

if __name__=="__main__":
    main()
