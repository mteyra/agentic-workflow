"""Offline regression checks for the native historical checkout exception."""
from contextlib import chdir
from pathlib import Path
from unittest.mock import patch
import json
import subprocess as sp
import tempfile
import unittest
from native import lanes


class Lanes(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.path=str(self.root/"checkout")
        self.git("init","--template=","-qb","main",self.path)
        self.local("commit","--allow-empty","-qm","order")
        self.order=self.local("rev-parse","HEAD").decode().strip()
        self.local("commit","--allow-empty","-qm","candidate")
        self.sha=self.local("rev-parse","HEAD").decode().strip()
        self.refs={"refs/taskforce/attempt/"+self.order+"/1":self.order,
                   "refs/taskforce/candidate/"+self.order+"/1":self.sha}
        for ref,sha in self.refs.items():
            self.local("update-ref",ref,sha)
        self.cfg=dict(project=str(self.root/"sample"),order="1"*40)
        self.current={self.path:self.sha}
        self.owner=dict(key="taskforce:"+self.order,value="run")
        self.actor=dict(threadId="v",latestRunId="v1",runCount=1,worktreePath=self.path,
                        branch="main",activeRunId=None,pendingRequestCount=0,status="completed",
                        pendingBackgroundTasks=[],waitingForInput=False,blockedOnThreadWait=False)
        self.rows=[self.actor]
        def step(name,result,actor=None):
            return dict(name=name,status="completed",result=result,threadId=actor)
        self.j=dict(run=dict(runId="run",workflow="tf-sample-wo-001",status="completed"),
                    steps=[step("assign","run"),step("build-1",{},"b"),
                           step("candidate-1",json.dumps(dict(checkout="missing"))),
                           step("verify-1",dict(candidate=self.sha),"v"),
                           step("checked-1",json.dumps(dict(checkout=self.path)))])
        self.cfg["history"]=lanes.history(self.cfg,self.refs,self.query)

    def git(self,*args):
        return sp.check_output(["git","--no-optional-locks","-c","user.name=Fixture","-c",
                                "user.email=fixture@example.invalid","-c","commit.gpgSign=false",*args],
                               cwd=self.root,env=dict(PATH="/usr/bin:/bin",GIT_CONFIG_NOSYSTEM="1",
                                                      GIT_CONFIG_GLOBAL="/dev/null"))

    def local(self,*args):
        return self.git("-C",self.path,*args)

    def query(self,cfg,*args):
        return {("workflow","store"):[self.owner],("workflow","show"):self.j,
                ("thread","list"):self.rows,("thread","show"):dict(thread=self.actor)}[args[:2]]

    def idle(self):
        with chdir(self.path):
            return lanes.idle(self.cfg,self.current,{},self.query)

    def test_warning_is_not_clean_evidence(self):
        for args in (("status",),("worktree","list"),("for-each-ref",)):
            result=sp.CompletedProcess(args,0,b"",b"incomplete enumeration")
            with patch.object(lanes.sp,"run",return_value=result):
                with self.assertRaisesRegex(ValueError,"incomplete Git"):
                    lanes.git(*args)

    def test_only_pinned_paths_and_regular_types(self):
        tracked=Path(self.path)/"src"
        tracked.mkdir()
        file=tracked/"path with spaces"
        file.write_text("fixture")
        self.local("add","src")
        self.local("commit","-qm","pinned source")
        sha=self.local("rev-parse","HEAD").decode().strip()
        def clean():
            with chdir(self.path):
                return lanes.clean(self.path,sha)
        self.assertTrue(clean())
        extra=tracked/"unexpected"
        extra.mkdir()
        self.assertFalse(clean())
        extra.rmdir()
        extra.symlink_to(self.root)
        self.assertFalse(clean())
        extra.unlink()
        moved=self.root/"preserved"
        file.rename(moved)
        self.assertFalse(clean())
        file.symlink_to(moved)
        self.assertFalse(clean())
        file.unlink()
        moved.rename(file)
        self.assertTrue(clean())
        # A nested repository can also be created inside a tracked directory.
        self.git("init","--template=","-qb","main",tracked)
        with patch.object(lanes,"git",wraps=lanes.git) as reader:
            self.assertFalse(clean())
            self.assertFalse(any("status" in call.args for call in reader.call_args_list))

    def test_root_administration_must_match(self):
        linked=self.root/"linked"
        self.local("worktree","add","-q","--detach",linked,self.sha)
        pointer=linked/".git"
        backup=self.root/"original"
        with chdir(self.path):
            self.assertTrue(lanes.clean(str(linked),self.sha))
            pointer.rename(backup)
            pointer.symlink_to(backup)
            self.assertFalse(lanes.clean(str(linked),self.sha))
            pointer.unlink()
            backup.rename(pointer)
            self.assertTrue(lanes.clean(str(linked),self.sha))

    def test_unreadable_directory_in_linked_checkout(self):
        linked=self.root/"linked"
        self.local("worktree","add","-q","-b","t3/verify",linked,self.sha)
        self.actor.update(worktreePath=str(linked),branch="t3/verify")
        self.j["steps"][-1]["result"]=json.dumps(dict(checkout=str(linked)))
        self.current={str(linked):self.sha}
        self.cfg["history"]=lanes.history(self.cfg,self.refs,self.query)
        self.assertEqual(self.idle(),{str(linked)})
        directory=linked/"unknown"
        directory.mkdir(mode=0o700)
        extra=directory/"extra"
        extra.write_bytes(b"retain")
        self.assertFalse(self.idle())
        try:
            directory.chmod(0)
            # Privileged test environments may still see the file. Neither case may qualify.
            try:
                self.assertFalse(self.idle())
            except ValueError as exc:
                self.assertEqual(str(exc),"incomplete Git lane evidence")
        finally:
            directory.chmod(0o700)
        self.assertEqual(extra.read_bytes(),b"retain")
        self.assertFalse(self.idle())
        extra.unlink()
        directory.rmdir()
        self.assertEqual(self.idle(),{str(linked)})

    def test_only_terminal_checked_pairs(self):
        self.assertEqual(self.idle(),{self.path})
        for state in ("running","paused","waiting","cancelled"):
            self.j["run"]["status"]=state
            self.assertFalse(lanes.history(self.cfg,self.refs,self.query))
        self.j["run"]["status"]="stopped"
        self.assertTrue(lanes.history(self.cfg,self.refs,self.query))
        self.j["steps"][-1]["status"]="failed"
        self.assertFalse(lanes.history(self.cfg,self.refs,self.query))
        self.assertIsNone(lanes.checkout('"clipped…'))

    def test_recheck_before_claim(self):
        self.assertTrue(self.idle())
        for change in (dict(status="running"),dict(latestRunId="different"),
                       dict(waitingForInput=True),dict(pendingBackgroundTasks=["task"])):
            self.rows=[dict(self.actor,**change)]
            self.assertFalse(self.idle())
        self.rows=[self.actor,dict(self.actor,status="running")]
        with self.assertRaisesRegex(ValueError,"ambiguous"):
            self.idle()
        self.rows=[]
        self.assertFalse(self.idle())
        self.rows=[self.actor]
        self.owner["value"]="new-owner"
        self.assertFalse(self.idle())
        self.query=lambda *args: (_ for _ in ()).throw(TimeoutError())
        with self.assertRaises(TimeoutError):
            self.idle()

    def test_live_actor_and_journal_drift(self):
        for key,value in (("pendingRequestCount",1),("activeRunId","new"),("branch","other"),
                          ("worktreePath","wrong"),("runCount",2)):
            old=self.actor[key]
            self.actor[key]=value
            self.assertFalse(self.idle())
            self.actor[key]=old
        self.j["run"]["status"]="running"
        self.assertFalse(self.idle())
        self.j["run"].update(status="completed",workflow="tf-sample-other-wo-003")
        self.assertFalse(self.idle())
        self.j["run"]["workflow"]="tf-sample-wo-001"
        self.rows.append(dict(self.actor,threadId="other"))
        original=self.query
        def second(cfg,*args):
            if args[:3]==("thread","show","other"):
                return dict(thread=self.rows[-1])
            return original(cfg,*args)
        self.query=second
        self.assertFalse(self.idle())

    def test_dirty_locked_changed_unknown(self):
        for p in (Path(self.path)/"extra",Path(self.path)/".git/locked",Path(self.path)/".git/MERGE_HEAD"):
            p.touch()
            self.assertFalse(self.idle())
            p.unlink()
        self.current[self.path]=self.order
        self.assertFalse(self.idle())
        self.current[self.path]=self.sha
        self.local("switch","-qc","changed")
        self.assertFalse(self.idle())
        self.assertFalse(lanes.idle({},self.current,{},self.query))

    def test_linked_head_and_shared_branch_locks(self):
        main=self.path
        linked=str(self.root/"linked")
        self.local("worktree","add","-q","-b","t3/verify",linked,self.sha)
        self.actor.update(worktreePath=linked,branch="t3/verify")
        self.j["steps"][-1]["result"]=json.dumps(dict(checkout=linked))
        self.current={linked:self.sha}
        self.cfg["history"]=lanes.history(self.cfg,self.refs,self.query)
        self.assertEqual(self.idle(),{linked})
        admin=Path(self.git("-C",linked,"rev-parse","--absolute-git-dir").decode().strip())
        for lock in (admin/"HEAD.lock",Path(main)/".git/refs/heads/t3/verify.lock"):
            lock.touch()
            self.assertFalse(self.idle())
            lock.unlink()
        # A searchable but unreadable admin directory must never hide an active lock.
        mode=admin.stat().st_mode & 0o777
        for name in ("HEAD.lock","index.lock"):
            lock=admin/name
            lock.touch()
            try:
                for restricted in (0o111,0o311):
                    admin.chmod(restricted)
                    self.assertFalse(self.idle())
            finally:
                admin.chmod(mode)
                lock.unlink()
        self.assertEqual(self.idle(),{linked})
        for options in ([],["--no-deref"]):
            with sp.Popen(["git","-C",linked,"update-ref",*options,"--stdin"],stdin=sp.PIPE,stdout=sp.PIPE,
                          text=True,env=dict(PATH="/usr/bin:/bin",GIT_CONFIG_NOSYSTEM="1",
                                             GIT_CONFIG_GLOBAL="/dev/null")) as tx:
                try:
                    tx.stdin.write(f"start\nupdate HEAD {self.order} {self.sha}\nprepare\n")
                    tx.stdin.flush()
                    self.assertEqual(tx.stdout.readline(),"start: ok\n")
                    self.assertEqual(tx.stdout.readline(),"prepare: ok\n")
                    self.assertTrue((admin/"HEAD.lock").is_file())
                    self.assertFalse(self.idle())
                    admin.chmod(0o311)
                    self.assertFalse(self.idle())
                finally:
                    admin.chmod(mode)
                    tx.communicate("abort\n",timeout=5)
            self.assertEqual(tx.returncode,0)
            self.assertEqual(self.idle(),{linked})

    def test_running_alias_and_inventory_change(self):
        alias=self.root/"alias"
        alias.symlink_to(self.path)
        original=self.query
        def second(cfg,*args):
            if args[:3]==("thread","show","active"):
                return dict(thread=self.rows[-1])
            return original(cfg,*args)
        self.query=second
        for path in (str(alias),self.path+"/"):
            self.rows=[self.actor,dict(self.actor,threadId="active",status="running",worktreePath=path)]
            self.assertFalse(self.idle())
        self.rows=[self.actor]
        def changed(cfg,*args):
            if args[:2]==("thread","show"):
                self.rows=[self.actor,dict(self.actor,threadId="new")]
            return original(cfg,*args)
        self.query=changed
        with self.assertRaisesRegex(ValueError,"inventory changed"):
            self.idle()

    def test_stale_claim_and_ambiguous_path(self):
        self.local("update-ref","refs/taskforce/attempt/"+self.order+"/1",self.sha)
        self.assertFalse(self.idle())
        self.j["steps"][1]["threadId"]="v"
        self.j["steps"][2]["result"]=self.j["steps"][-1]["result"]
        with self.assertRaisesRegex(ValueError,"ambiguous"):
            lanes.history(self.cfg,self.refs,self.query)


if __name__=="__main__":
    unittest.main(verbosity=2)
