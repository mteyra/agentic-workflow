"""Portable release checks. Uses local disposable repositories and no provider."""
from pathlib import Path
import json
import os
import tempfile
import unittest

import factory


class Factory(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dest=Path(tmp.name)/"example"
        self.files=factory.verified()

    def test_creation_and_repeat(self):
        factory.apply(self.dest,self.files,factory.VERSION,dry=True)
        self.assertFalse(self.dest.exists())
        factory.apply(self.dest,self.files,factory.VERSION)
        self.assertFalse(factory.git(self.dest,"remote"))
        self.assertFalse(json.loads((self.dest/"profiles.json").read_bytes())["authorized"])
        with self.assertRaises(ValueError):
            factory.apply(self.dest,self.files,factory.VERSION)
        with self.assertRaises(ValueError):
            factory.apply(self.dest,self.files,factory.VERSION,upgrade=True)
        factory.git(self.dest,"switch","-qc","review-upgrade")
        for plan in (True,False):
            factory.apply(self.dest,self.files,factory.VERSION,upgrade=True,dry=plan)
        self.assertFalse(factory.git(self.dest,"status","--porcelain"))
        with self.assertRaises(ValueError):
            factory.apply(self.dest,self.files,"2.0.0-rc.2",upgrade=True)

    def test_owner_file_and_managed_conflicts(self):
        factory.apply(self.dest,self.files,factory.VERSION)
        factory.git(self.dest,"switch","-qc","review-upgrade")
        path=self.dest/"AGENTS.md"
        path.write_text("Keep local policy.\n")
        factory.git(self.dest,"commit","-qam","Local customization")
        for name in ("PROJECT.md","AGENTS.md"):
            proposed={**self.files,name:b"upstream change"}
            with self.assertRaises(ValueError):
                factory.apply(self.dest,proposed,"2.0.1",upgrade=True)
        self.assertFalse(factory.git(self.dest,"status","--porcelain"))


if __name__=="__main__":
    os.environ.update(GIT_CONFIG_NOSYSTEM="1",GIT_CONFIG_GLOBAL="/dev/null",
                      GIT_AUTHOR_NAME="Fixture",GIT_COMMITTER_NAME="Fixture",
                      GIT_AUTHOR_EMAIL="fixture@example.invalid",GIT_COMMITTER_EMAIL="fixture@example.invalid")
    unittest.main(verbosity=2)
