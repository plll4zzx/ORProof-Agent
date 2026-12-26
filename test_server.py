import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from server import Bridge, PIN, digest, save


class BridgeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        archive = root / "snapshot.zip"
        with zipfile.ZipFile(archive, "w") as z:
            z.comment = PIN.encode()
        task = root / "task.json"
        task.write_bytes(b"{}")
        save(root / "host.json", {p.name:digest(p.read_bytes()) for p in (task,archive)})
        self.b = Bridge(root / "host.json")

    def test_bounds(self):
        for args in (("shell","x"),("check"," "),("run","x"*65537),("run","x","../x")):
            with self.assertRaises(ValueError):
                self.b.execute(*args)
        self.assertFalse(self.b.runs.exists())

    def test_changed_task(self):
        self.b.task.write_bytes(b"[]")
        with self.assertRaises(ValueError):
            self.b.execute("run","x")

    @patch("server.subprocess.run")
    def test_unknown_or_missing_evidence(self, run):
        for output in (b"not json", b'{"status":"proved"}',
                       b'{"status":"executed","task":"t","revision":"r"}'):
            run.return_value = subprocess.CompletedProcess([],0,output,b"")
            self.assertEqual(self.b.execute("run","x")["transport"], "unrecognized")

    @patch("server.subprocess.run", side_effect=subprocess.TimeoutExpired("orproof",60))
    def test_timeout_and_modified_candidate(self, run):
        result = self.b.execute("check","a")
        self.assertEqual(result["transport"],"timeout")
        key = result["id"]
        self.assertEqual(self.b.read(key)["program"],"a")
        (self.b.runs / key / "candidate.orp").write_bytes(b"b")
        with self.assertRaises(ValueError):
            self.b.read(key)

    def test_missing_lean_is_not_proof(self):
        result = self.b.execute("prove","program v1")
        self.assertEqual(result["transport"],"unavailable")
        self.assertNotIn("cli",result)
        with self.assertRaises(ValueError):
            self.b.replay(result["id"])
        with self.assertRaises(ValueError):
            self.b.execute("check","a",previous=result["id"])

    def test_reject_unsupported_snapshot(self):
        self.b.pin = "f"*40
        with self.assertRaises(ValueError):
            self.b.verify()

    def test_reject_module_names_and_total_size(self):
        for modules in ({"../x.orp":"b"},{"NUL.orp":"c"},{"CANDIDATE.orp":"d"},
                        {"X.orp":"a","x.orp":"b"},{"A.orp":"a"*65536},
                        {f"A{i}.orp":"a" for i in range(32)}):
            with self.assertRaises(ValueError):
                self.b.execute("check","a",modules=modules)
        self.assertFalse(self.b.runs.exists())

    def test_altered_receipt_and_history(self):
        r = self.b.execute("prove","a",modules={"One.orp":"math v1"})
        key = r["id"]
        self.assertEqual(self.b.read(key)["modules"],{"One.orp":"math v1"})
        path = self.b.runs/key/"receipt.json"
        path.write_bytes(b"{}")
        with self.assertRaises(ValueError):
            self.b.replay(key)
        self.assertEqual(self.b.history(),[{"id":key,"transport":"damaged"}])

    def test_identity_substitution(self):
        a = self.b.execute("prove","a")
        b = self.b.execute("prove","b")
        for name in ("receipt.json","receipt.sha256"):
            (self.b.runs/a["id"]/name).write_bytes((self.b.runs/b["id"]/name).read_bytes())
        with self.assertRaisesRegex(ValueError,"identity mismatch"):
            self.b.read(a["id"])

    @patch("server.subprocess.run")
    def test_cli_open(self, run):
        run.return_value = subprocess.CompletedProcess([],2,b'{"status":"open","reason":"bad input"}',b"")
        result = self.b.execute("check","error")
        self.assertEqual(result["transport"],"open")
        self.assertEqual(self.b.summary(result["id"])["cli"]["reason"],"bad input")

    @patch("server.subprocess.run")
    def test_bad_core_task_digest(self, run):
        def fake(cmd, **options):
            dest = Path(cmd[cmd.index("--output")+1])
            dest.mkdir()
            fields = dict(status="executed",task="t",revision="r",action="run",input="wrong")
            save(dest/"report.json",fields)
            return subprocess.CompletedProcess([],0,json.dumps(fields).encode(),b"")
        run.side_effect = fake
        self.assertEqual(self.b.execute("run","a")["transport"],"unrecognized")

    def test_pre_registration(self):
        from experiment import freeze, register
        root = self.b.root
        (root/"server.py").write_bytes(b"stub")
        cfg = root/"host.json"
        cfg.write_text(json.dumps(dict(self.b.cfg,lean_version=None)))
        dest = root/"registration"
        token = freeze(root,dest,"test-model",30,4)
        with self.assertRaises(ValueError):
            register(dest,"wrong",self.b.task,"test")
        register(dest,token,self.b.task,"test")
        with self.assertRaises(FileExistsError):
            register(dest,token,self.b.task,"test")
        rows = json.loads((dest/(self.b.cfg["task.json"]+".json")).read_bytes())["attempts"]
        self.assertEqual(len(rows),16)
        self.assertEqual({r["status"] for r in rows},{"pending"})

    @patch("server.subprocess.run")
    def test_distinct_baseline_and_inventory(self, run):
        from server import BASELINES, INVENTORIES
        self.assertEqual(BASELINES.keys(), INVENTORIES.keys())
        def fake(cmd, **options):
            self.assertEqual(options["env"]["ORPROOF_BASELINE"],BASELINES[PIN])
            dest = Path(cmd[cmd.index("--output")+1])
            dest.mkdir()
            fields = dict(status="lowered",revision="r",task="t",action="check",
                          input=self.b.cfg["task.json"],inventory=inventory)
            save(dest/"report.json",fields)
            return subprocess.CompletedProcess([],0,json.dumps(fields).encode(),b"")
        run.side_effect = fake
        for inventory, expected in ((BASELINES[PIN],"unrecognized"),(INVENTORIES[PIN],"completed")):
            self.assertEqual(self.b.execute("check","a")["transport"],expected)
