"""Fake-only acceptance of the distinction between a process loss and a concluded failure."""
import hashlib,json,subprocess,unittest
from pathlib import Path
import test_series_recover as support

def tree(p):
    return {str(f.relative_to(p)):support.sha(f) for f in p.rglob("*") if f.is_file()}

class QuarantineTest(unittest.TestCase):
    setUp=support.ControllerTest.setUp
    call=support.ControllerTest.call

    def fresh(self,brain):
        b=self.base/"next-brain"; b.write_text(brain);b.chmod(0o700)
        s=self.base/"new";rc=subprocess.run(self.basecmd+["new-smoke","--state",str(s),"--prior-state",str(self.state),"--prior-scope",self.sid,"--candidate",str(b),"--candidate-sha",support.sha(b)],env=self.env,text=True,capture_output=True)
        self.assertEqual(rc.returncode,0,rc.stderr)
        self.state=s;self.sid=rc.stdout.strip();self.args=["--state",str(s),"--scope",self.sid]

    def status(self):return json.loads(self.call("status").stdout)

    def assert_hard_stop(self,why):
        before=tree(self.state);st=self.status()
        self.assertEqual(st["disposition"],"QUARANTINED");self.assertFalse(st["may_resume"]);self.assertIsNone(st["next_permitted_fixture"]);self.assertIn(why," ".join(st["reasons"]))
        for options in [[],["--finish-failed-series","--max-games","10"]]:
            r=self.call("resume",*options);self.assertEqual(r.returncode,2,r.stdout);self.assertIn("QUARANTINED",r.stderr)
        self.assertEqual(tree(self.state),before,"an inspection or retry changed a completed attempt, result or marker")

    def test_real_fake_timeout_never_replayed_even_with_legacy_void(self):
        self.fresh(support.FAKE+"\n# deliberately delayed\n");self.pause.touch()
        self.assertTrue(self.status()["may_resume"])
        r=self.call("resume","--max-games","2");self.assertEqual(r.returncode,2);self.assertIn("deadline",r.stderr)
        att,=list((self.state/"attempts").iterdir())
        self.assertEqual(json.loads((att/"exit.json").read_text())["code"],2)
        self.assertEqual(json.loads((att/"record.json").read_text())["status"],"incomplete")
        self.assertFalse((att/"VOID.json").exists());self.assertFalse(list((self.state/"games").iterdir()))
        self.pause.unlink() # engines would now succeed; a replay is still prohibited
        self.assert_hard_stop("deadline")
        (att/"VOID.json").write_text('{"scored":false,"reason":"obsolete replay-safe classification"}\n')
        self.assert_hard_stop("deadline")
        self.assertEqual(self.status()["ledger_cursor"],1)

    def test_protocol_bad_reply_is_a_concluded_nonscore(self):
        self.fresh(support.FAKE.replace('x,y=(2+i,12)', 'if i: reply("BROKEN MOVE");return\n    x,y=(2+i,12)'))
        r=self.call("resume");self.assertIn("invalid move response",r.stderr)
        self.assert_hard_stop("invalid move response")

    def test_exit2_alone_is_not_a_host_loss(self):
        att=self.state/"attempts"/"g09-only-exit";att.mkdir()
        (att/"exit.json").write_text('{"code":2}\n')
        self.assert_hard_stop("worker exited with code 2")
        self.assertEqual(self.status()["counts"],{"loss":8})

    def test_concluded_marker_when_record_and_exit_publication_interrupted(self):
        att=self.state/"attempts"/"g09-only-marker";att.mkdir()
        hdr={"fixture":9,"opening":self.opens[4],"candidate_color":1}
        (att/"moves.jsonl").write_text(support.pl(hdr)+support.pl({"status":"incomplete","winner":0,"error":"overlong engine output"}))
        self.assert_hard_stop("overlong engine output")

    def test_newly_found_failed_attempt_on_already_scored_fixture_blocks_entire_series(self):
        self.fresh(support.FAKE+"\n# distinct normal candidate\n")
        self.assertEqual(self.call("resume","--max-games","1").returncode,0)
        att=self.state/"attempts"/"g01-recovered-historical";att.mkdir()
        (att/"VOID.json").write_text('{"scored":false}\n')
        (att/"exit.json").write_text('{"code":2}\n')
        self.assert_hard_stop("worker exited with code 2")
        st=self.status();self.assertEqual((st["finished"],st["ledger_cursor"]),(1,2))

    def test_unjournalled_output_from_dead_process_is_not_guessed(self):
        self.fresh(support.FAKE+"\n# distinct normal candidate\n")
        self.assertEqual(self.call("resume","--max-games","1").returncode,0)
        # This is a disposable fake only: simulate a host snapshot taken after
        # an engine reply, before acknowledgement, closure, and record promotion.
        att,=list((self.state/"attempts").iterdir());(self.state/"games"/"01.json").unlink()
        for name in ("record.json","exit.json","engine-exits.json"):(att/name).unlink()
        jp=att/"moves.jsonl";rows=jp.read_text().splitlines();jp.write_text("\n".join(rows[:-2])+"\n")
        for role in ("candidate","opponent"):
            f=att/(role+".stdin");f.write_text("\n".join(r for r in f.read_text().splitlines() if r!="END")+"\n")
        self.assert_hard_stop("raw moves differ")

    def test_old_import_is_read_only_and_wrong_scope_always_refused(self):
        q=self.state/"scope.json";obj=json.loads(q.read_text());obj.pop("recovery_protocol");obj.pop("controller_sha256");obj.pop("host_cpu")
        q.write_text(support.pl(obj));self.sid=support.sha(q);self.args[-1]=self.sid
        self.assertEqual(self.status()["disposition"],"IDENTITY_READ_ONLY");self.assertFalse(self.status()["may_resume"])
        before=tree(self.state)
        self.assertIn("identity mismatch",self.call("resume","--finish-failed-series").stderr)
        self.args[-1]="f"*64
        self.assertIn("scope ID mismatch",self.call("status").stderr)
        self.assertIn("scope ID mismatch",self.call("resume","--finish-failed-series").stderr)
        self.assertEqual(tree(self.state),before)

if __name__=="__main__":unittest.main()
