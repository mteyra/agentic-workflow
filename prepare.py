"""Install one manual definition on this host from trusted release bytes only."""
from pathlib import Path
import argparse
import json
import os
import re
import shutil
import subprocess as sp
import tempfile
import factory
from native import recover,lanes

ROOT=Path(__file__).resolve().parent
V1={
    "taskforce.json":"0172534bca8db745c2e672c95f6be132c2a827f06c81e0476deffb7835fc023c",
    "workflow/shell/hooks/guard.py":"bbf87c224be49a68767ee1c7008e3d021ddca9c9a9134f5efdd5d68394b9762f",
    "workflow/shell/hooks/test_guard.py":"a460a39589c6de9ae866184af687162ce2f733037b3365ec6a2972ba2c739187"
}

def bind(project,name,order,thread,directory,dry,recovery=None):
    project=factory.canonical(project)
    source=factory.verified()
    if project.resolve()!=project or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,40}",project.name):
        raise ValueError("use a canonical project path with a short lowercase slug")
    if not re.fullmatch(r"[A-Z]+-[0-9]{3,}",name) or not re.fullmatch("[0-9a-f]{40}",order):
        raise ValueError("expected order ID and full SHA")
    if not re.fullmatch(r"[A-Za-z0-9:_-]+",thread):
        raise ValueError("missing Architect thread")
    if factory.git(project,"rev-parse","--show-toplevel")!=str(project):
        raise ValueError("wrong project root")
    base=factory.git(project,"rev-parse","refs/heads/main")
    flow="tf-"+project.name+"-"+name.lower()
    if recovery and not re.fullmatch("[0-9a-f]{32}",recovery):
        raise ValueError("expected stopped T3 run ID")
    install=flow+"-recovery" if recovery else flow
    policy=directory/install
    target=directory/(install+".ts")
    if directory.resolve()!=directory or policy.exists() or target.exists():
        raise ValueError("check existing installation or conflicting project/ID")
    cfg=dict(name=flow,project=str(project),thread=thread,id=name,base=base,order=order,
             label=name,policy=str(policy/"bridge.py"))
    for rel,data in source.items():
        if rel in factory.OWNED:
            continue
        actual=sp.check_output(["git","-C",project,"show",base+":"+rel])
        # Exact historical managed bytes only for the v1 stopped-run importer.
        if recovery and rel in V1:
            if factory.digest(actual)!=V1[rel]:
                raise ValueError("review legacy policy drift in "+rel)
        elif actual!=data:
            raise ValueError("review managed policy drift in "+rel)
    if recovery:
        cfg["recovery"]=recover.collect(cfg,recovery)
        cfg["name"]=install
    cli=shutil.which("t3")
    if not cli or not Path(cli).is_absolute():
        raise ValueError("trusted T3 CLI required")
    cfg.update(cli=cli,home=str(directory.parent))
    refs=dict(line.split() for line in factory.git(project,"for-each-ref","--format=%(refname) %(objectname)",
                                                   "refs/taskforce").splitlines())
    cfg["history"]=lanes.history(cfg,refs)
    files={"lanes.py":(ROOT/"native/lanes.py").read_bytes(),"gate.py":source["workflow/gate.py"],"record.py":source["workflow/record.py"],
           "bridge.py":(ROOT/"native/bridge.py").read_bytes(),"binding.json":json.dumps(cfg).encode()}
    with tempfile.TemporaryDirectory() as d:
        for path,body in files.items():
            (Path(d)/path).write_bytes(body)
        output=sp.check_output(["/usr/bin/python3","-IB",Path(d)/"bridge.py"],input=b'{"op":"inspect"}',
                               cwd=project,env=dict(PATH="/usr/bin:/bin",HOME=os.environ["HOME"],
                               GIT_NO_REPLACE_OBJECTS="1",GIT_OPTIONAL_LOCKS="0"))
        info=json.loads(output)
    binding={k:v for k,v in cfg.items() if k not in ("history","recovery","home","cli")}
    binding["retained"]=len(cfg["history"])
    definition=(ROOT/"native/taskforce.ts").read_text().replace("__BINDING__",json.dumps(binding))
    sp.run(["node","--input-type=module","--check"],input=definition,text=True,check=True)
    print(json.dumps(dict(flow=install,order=info["order"],models=info["models"],active=info["active"],
                          recovery=recovery,claimed=len(cfg.get("recovery",{}).get("history",[]))),indent=2))
    if dry:
        return
    policy.mkdir(mode=0o700)
    for path,body in files.items():
        with (policy/path).open("xb") as file:
            file.write(body)
    with target.open("x") as file:
        file.write(definition)
    print("Manual definition installed. No workflow launched.")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project",type=Path)
    parser.add_argument("id")
    parser.add_argument("order")
    parser.add_argument("thread")
    parser.add_argument("--recover",metavar="RUN",help="reconcile a stopped v1 mixed FAIL/UNKNOWN against the same SHA")
    parser.add_argument("--install",action="store_true",help="install in this user's T3 home, default is inspection only")
    args=parser.parse_args()
    base=Path(os.environ.get("T3CODE_HOME",Path.home()/".t3"))
    bind(args.project,args.id,args.order,args.thread,base/"workflows",not args.install,args.recover)
