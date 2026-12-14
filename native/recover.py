"""Read-only import of a stopped v1 journal. Reject incomplete or ambiguous evidence."""
import json
import subprocess as sp


def read(*args):
    return json.loads(sp.check_output(["t3",*args,"--json"],timeout=20))


def check(ok):
    if not ok:
        raise ValueError("unsupported recovery or inconsistent T3 evidence")


def candidate_result(raw):
    # T3 v0.1.16 may clip the JSON-encoded string after its receipt. Decode
    # only a complete prefix, never guess at missing fields or parse source.
    if raw.startswith('"'):
        prefix,sep,_=raw.partition(r', \"files\": ')
        check(sep)
        raw=json.loads(prefix+'}"')
    return json.loads(raw)


def collect(cfg,run_id,query=read):
    j=query("workflow","show",run_id)
    run=j["run"]
    check(run["runId"]==run_id and run["workflow"]==cfg["name"] and run["version"]==1
          and run["subject"]["address"]["threadId"]==cfg["thread"] and run["status"]=="stopped"
          and run["detail"]=="verification unavailable, unknown or inconsistent")
    key="taskforce:"+cfg["order"]
    check(query("workflow","store","list",key)==[dict(key=key,value=run_id)])
    steps={s["name"]:s for s in j["steps"]}
    check(len(steps)==len(j["steps"]) and all(s["status"]=="completed" and s["attempts"]==1 for s in steps.values()))
    def result(key):
        return steps[key]["result"]
    answer=result("owner")
    check(answer["choice"]=="go" and answer["answeredBySession"].strip() and answer["answeredAt"]
          and result("assign")==run_id)
    info=json.loads(result("inspect"))
    n=sum(k.startswith("claim-") for k in steps)
    check(1<=n<=3 and list(steps)[-1]=="verify-"+str(n))
    history=[]
    done={}
    actors=set()
    parent=cfg["order"]
    for i in range(1,n+1):
        suffix="-"+str(i)
        c=candidate_result(result("candidate"+suffix))
        receipt=c["receipt"]
        v=result("verify"+suffix)
        check(receipt["candidate"]==v["candidate"] and v["verdict"]=="FAIL" and v["summary"].strip()
              and type(receipt["testsPassed"]) is bool and receipt["tests"].strip()
              and [x["criterion"] for x in v["checks"]]==info["order"]["criteria"]
              and all(x["evidence"].strip() for x in v["checks"]))
        statuses={x["status"] for x in v["checks"]}
        check(statuses<={"PASS","FAIL","UNKNOWN"} and "FAIL" in statuses and ("UNKNOWN" in statuses)==(i==n))
        pair=dict(verification={**v,**receipt},reviews=[])
        for role,step,sha,model in zip(("builder","verifier"),("build","verify"),(parent,v["candidate"]),info["models"],strict=True):
            actor=steps[step+suffix]["threadId"]
            t=query("thread","show",actor,"--messages","1")["thread"]
            path=t["worktreePath"]
            check(actor and actor.casefold() not in actors and t["threadId"]==actor and path and path not in done
                  and t["runtimeMode"]=="approval-required" and t["status"]=="completed"
                  and not t["pendingRequestCount"] and t["providerInstanceId"]==model["instanceId"]
                  and t["model"]==model["model"])
            if role=="builder":
                check(path==c["checkout"] and c["before"][cfg["project"]]==cfg["order"]
                      and c["before"][path]==parent and done.items()<=c["before"].items())
            elif i<n:
                check(json.loads(result("checked"+suffix))["checkout"]==path)
            actors.add(actor.casefold())
            pair[role]=actor
            done[path]=sha
        history.append(pair)
        parent=v["candidate"]
    return dict(run=run_id,answeredAt=answer["answeredAt"],order=info["order"],models=info["models"],
                done=done,history=history)
