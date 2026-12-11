"""Small local fake engines only. No Rapfi, network, or costly matches."""
import hashlib, importlib.util, json, os, platform, signal, subprocess, sys, tempfile, time, unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]; CTRL=ROOT/"tools/series_recover.py"
CORE=Path(os.getenv("SERIES_TEST_MATCH",str(ROOT/"tools/match.py")))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def pl(s): return json.dumps(s)+"\n"
FAKE='''#!/usr/bin/env python3
import json,os,sys,time
from pathlib import Path
own=0;i=0;buf=[];loading=False;warm=True
def reply(s):print(s,flush=True)
def step():
    global i
    # In .case test only, stall after the first full move, then recover on retry.
    if Path(os.environ.get("FAKE_PAUSE","/never")).exists() and not i==0: time.sleep(25)
    x,y=(2+i,12) if own==1 else (2*i,2)
    i+=1;reply(f"{x},{y}")
for l in sys.stdin:
    l=l.strip()
    if l=="END":break
    elif l.startswith("INFO") or l=="YXHASHCLEAR":pass
    elif l.startswith("START"):reply("OK")
    elif l=="RESTART":warm=False; reply("OK")
    elif l=="BOARD":loading=True;buf=[]
    elif loading and l!="DONE":buf.append(list(map(int,l.split(","))))
    elif l=="DONE":
        loading=False
        if warm:reply("6,7")
        else:
            own=1 if len(buf)%2==0 else 2;step()
    elif l=="BEGIN":own=1;step()
    elif l.startswith("TURN"):step()
'''
class ControllerTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name);self.legacy=self.base/"legacy";self.legacy.mkdir()
        self.asset=self.base/"assets";self.asset.mkdir();self.state=self.base/"state";self.pause=self.base/"pause"
        self.env=dict(os.environ,FAKE_PAUSE=str(self.pause));self.brains=[]
        for i in range(2):
            b=self.asset/f"brain{i}";b.write_text(FAKE);b.chmod(0o700);self.brains.append(b)
        spec=importlib.util.spec_from_file_location("case_runner",CORE)
        runner=importlib.util.module_from_spec(spec);spec.loader.exec_module(runner)
        self.opens=json.loads(json.dumps(runner.OPENINGS))
        m={"type":"manifest","schema":1,"rule":"standard","size":15,"games":10,"turn_ms":20000,"start_ms":2000,
           "platform":platform.platform(),"cpu_affinity":sorted(os.sched_getaffinity(0)),"candidate_info":[],
           "opponent_info":["strength 100","thread_num 9","pondering 0"],
           "candidate_hashclear":False,"opponent_hashclear":True,"unscored_symmetric_warmup":True,
           "candidate_sha256":sha(self.brains[0]),"opponent_sha256":sha(self.brains[1]),
           "candidate_argv":[str(self.brains[0])],"opponent_argv":[str(self.brains[1])]}
        self.src=self.legacy/"standard.jsonl";self.src.write_text(pl(m))
        for i in range(9):
            opening=self.opens[i//2]; color=1+i%2
            hd={"game_id":i+1,"opening":opening,"candidate_color":color};jpath=self.legacy/f"standard.jsonl.game{i+1:02}.jsonl"
            journal=pl(hd);moves=[]
            for n in range(1 if i==8 else (10 if color==1 else 9)):
                c=1+n%2; xy=[2+n//2,12] if c!=color else [2*(n//2),2];elapsed=1000
                moves.append([*xy,elapsed]);journal+=pl(dict(ply=n+len(opening)+1,color=c,xy=xy,ns=elapsed))
            if i<8:
                g=dict(type="game",id=i+1,pair=i//2+1,candidate_color=color,opening=opening,moves=moves,winner=3-color,status="won")
                with self.src.open("a") as f:f.write(pl(g))
                journal+=pl(dict(status="won",winner=3-color,error=None))
            jpath.write_text(journal)
        extras=[]
        for n in ("config.toml","mix9svqstandard_bs15.bin.lz4","model210901.bin"):
            a=self.asset/n;a.write_text("fixture "+n);extras+=["--asset",n+"="+sha(a)]
        self.extras=extras
        self.basecmd=[sys.executable,"-B",str(CTRL)]
        cmd=self.basecmd+["import","--state",str(self.state),"--legacy",str(self.legacy),
              "--candidate",str(self.brains[0]),"--opponent",str(self.brains[1]),"--runner",str(CORE),
              "--source-sha",sha(self.src),"--runner-sha",sha(CORE)]+extras
        r=subprocess.run(cmd,capture_output=True,text=True,env=self.env);self.assertEqual(r.returncode,0,r.stderr);self.sid=r.stdout.strip()
        self.args=["--state",str(self.state),"--scope",self.sid]
    def call(self,action,*extra):
        return subprocess.run(self.basecmd+[action]+self.args+list(extra),env=self.env,capture_output=True,text=True,timeout=8)
    def test_integrity_and_failed_score_rail(self):
        st=json.loads(self.call("status").stdout);self.assertEqual(st["counts"],{"loss":8});self.assertEqual(st["legacy_void"][0]["last_ply"],5)
        r=self.call("resume");self.assertNotEqual(r.returncode,0);self.assertIn("already impossible",r.stderr)
        self.assertFalse(list((self.state/"attempts").iterdir()))
        (self.state/"assets/candidate").write_text("changed");r=self.call("resume","--finish-failed-series")
        self.assertIn("pinned file mismatch",r.stderr);self.assertFalse(list((self.state/"attempts").iterdir()))
    def test_fresh_candidate_two_game_diagnostic_and_mixed_identity_refused(self):
        new=self.base/"new-brain";new.write_text(FAKE+"\n# fresh fake build\n");new.chmod(0o700)
        nextstate=self.base/"fresh-series"
        cmd=self.basecmd+["init","--state",str(nextstate),"--prior-state",str(self.state),"--prior-scope",self.sid,
             "--candidate",str(self.brains[0]),"--candidate-sha",sha(self.brains[0]),"--opponent",str(self.brains[1]),
             "--opponent-sha",sha(self.brains[1]),"--runner",str(CORE),"--runner-sha",sha(CORE),
             "--rule","freestyle","--games","2","--turn-ms","500","--threads","1"]+self.extras
        same=subprocess.run(cmd,capture_output=True,text=True,env=self.env)
        self.assertIn("must differ from baseline",same.stderr)
        cmd[cmd.index("--candidate")+1]=str(new);cmd[cmd.index("--candidate-sha")+1]=sha(new)
        # Quick new-smoke CLI supplies original archived runner/opponent/options itself.
        cmd=self.basecmd+["new-smoke","--state",str(nextstate),"--prior-state",str(self.state),
             "--prior-scope",self.sid,"--candidate",str(new),"--candidate-sha",sha(new)]
        good=subprocess.run(cmd,capture_output=True,text=True,env=self.env)
        self.assertEqual(good.returncode,0,good.stderr)
        newargs=["--state",str(nextstate),"--scope",good.stdout.strip()]
        r=subprocess.run(self.basecmd+["resume"]+newargs+["--max-games","2"],capture_output=True,text=True,timeout=10,env=self.env)
        self.assertEqual(r.returncode,0,r.stderr)
        st=subprocess.run(self.basecmd+["status"]+newargs,capture_output=True,text=True,env=self.env)
        d=json.loads(st.stdout);self.assertEqual((d["profile"],d["finished"],d["games"]),("diagnostic",2,2))
        self.assertEqual(json.loads(self.call("status").stdout)["finished"],8)

    def test_terminal_prefix_without_exit_or_marker_must_not_be_voided(self):
        att=self.state/"attempts"/"g09-injected-crash";att.mkdir()
        opening=self.opens[4]; rows=[dict(fixture=9,opening=opening,candidate_color=1)]
        for n in range(9):
            xy=[2+n//2,12] if n%2==0 else [2*(n//2),2]
            rows.append(dict(ply=len(opening)+n+1,color=1+n%2,xy=xy,ns=1000))
        (att/"moves.jsonl").write_text("".join(map(pl,rows)))
        r=self.call("resume","--finish-failed-series")
        self.assertIn("terminal",r.stderr)
        self.assertFalse((att/"VOID.json").exists());self.assertFalse((self.state/"games/09.json").exists())

    def test_midgame_kill_lock_resume_and_exactly_once(self):
        before=[sha(p) for p in sorted((self.state/"games").glob("*.json"))];self.pause.touch()
        cmd=self.basecmd+["resume"]+self.args+["--finish-failed-series","--max-games","1"]
        proc=subprocess.Popen(cmd,env=self.env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            deadline=time.monotonic()+6
            while time.monotonic()<deadline:
                logs=list((self.state/"attempts").glob("*/moves.jsonl"))
                if logs and len(logs[0].read_text().splitlines())>=3:break
                time.sleep(.02)
            else: self.fail("candidate never reached deliberate interruption: "+str(proc.poll()))
            attempt=logs[0].parent
            self.assertIn("another controller",self.call("resume","--finish-failed-series").stderr)
            proc.kill();proc.wait(timeout=3);self.pause.unlink()
        finally:
            if proc.poll() is None:proc.kill()
            proc.communicate(timeout=3)
        for _ in range(50):
            r=self.call("resume","--finish-failed-series","--max-games","1")
            if "another controller" not in r.stderr:break
            time.sleep(.05)
        self.assertEqual(r.returncode,0,r.stderr);self.assertTrue((attempt/"VOID.json").is_file())
        self.assertTrue((attempt/"heartbeat.jsonl").is_file())
        new=[v for v in (self.state/"attempts").glob("g09-*") if v!=attempt][0]
        for n in ("candidate.stdin","candidate.stderr","candidate.stdout","opponent.stdin","opponent.stderr","opponent.stdout","exit.json","engine-exits.json","record.json"):
            self.assertTrue((new/n).exists(),n)
        games=self.state/"games";self.assertEqual(before,[sha(games/f"{j:02}.json") for j in range(1,9)])
        self.assertEqual(json.loads((games/"09.json").read_text())["candidate_color"],1)
        # Simulate a clean terminal record waiting for promotion after crash.
        newg=(games/"09.json").read_bytes();(games/"09.json").unlink()
        r=self.call("resume","--finish-failed-series","--max-games","1");self.assertEqual(r.returncode,0,r.stderr)
        self.assertEqual((games/"09.json").read_bytes(),newg)
        self.assertEqual(json.loads((games/"10.json").read_text())["candidate_color"],2)
        allcount=len(list((self.state/"attempts").iterdir()))
        self.assertEqual(self.call("resume","--finish-failed-series").returncode,0)
        self.assertEqual(len(list((self.state/"attempts").iterdir())),allcount)
        self.assertEqual(json.loads(self.call("status").stdout)["finished"],10)
if __name__=="__main__":unittest.main()
