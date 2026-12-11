"""Non-game protocol diagnostic: compare two binaries on the prewritten pivot fixtures."""
import argparse
import hashlib
import json
import pathlib
import subprocess
import time


def targets(a, d, rule):
    """Independent straight rays for actual next-ply (not bitboard) adjudication."""
    out = set()
    for x in range(15):
        for y in range(15):
            if (x,y) in a or (x,y) in d: continue
            for dx,dy in ((1,0),(0,1),(1,1),(1,-1)):
                run = 1
                for sign in (-1,1):
                    k = 1
                    while (x+sign*k*dx,y+sign*k*dy) in a:
                        run += 1; k += 1
                if run == 5 or (rule == 0 and run > 5): out.add((x,y)); break
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument('old'); p.add_argument('new'); p.add_argument('--ms', type=int, default=150)
    args = p.parse_args()
    output = {'nominal_ms': args.ms, 'scope': 'Synthetic tactics only; not matches or independent strength samples.', 'engines': []}
    for engine in (args.old, args.new):
        digest = hashlib.sha256(pathlib.Path(engine).read_bytes()).hexdigest()
        row = {'sha256': digest, 'cases': []}
        with subprocess.Popen([engine], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1) as proc:
            def command(s):
                proc.stdin.write(s + '\n'); proc.stdin.flush()
            def response():
                line = proc.stdout.readline().strip()
                if not line: raise RuntimeError('missing protocol response')
                return line
            command('START 15'); assert response() == 'OK'
            command(f'INFO timeout_turn {args.ms}')
            command('BEGIN'); assert response() == '7,7'  # equal cold table warm-up in both engines
            for f in (1, 2):
                for rule in (1, 0):
                    for side in (1, 2):
                        for transform in (0, 3):  # same subset as entry-point unit test
                            a = [(4,7),(5,7),(8,7),(6,4),(6,5)]
                            d = [(3,7),(11,4),(11,5),(11,6),(0,1)]
                            if f == 2: a.append((4,8)); d.append((6,3))
                            if side == 2: d.append((14,0))
                            def tf(x,y):
                                return (y,14-x) if transform else (x,y)
                            command(f'INFO rule {rule}')
                            a, d = {tf(*m) for m in a}, {tf(*m) for m in d}
                            def query(a, d):
                                pos = [f'{x},{y},{field}' for coords,field in ((a,1),(d,2)) for x,y in sorted(coords)]
                                start = time.monotonic()
                                command('BOARD\n' + '\n'.join(pos) + '\nDONE')
                                ans = tuple(map(int,response().split(',')))
                                return ans, round(1000*(time.monotonic()-start),2)
                            moves=[]; wall=0; status='unclassified (bounded to 7 attacking turns)'
                            for turn in range(7):
                                m,elapsed = query(a,d)
                                if not moves: wall=elapsed
                                moves.append(m)
                                if m in targets(a,d,rule): status='won immediately'; break
                                if m in a|d or not all(0<=v<15 for v in m): raise RuntimeError('illegal move')
                                a=a|{m}
                                if targets(d,a,rule): status='gives defender immediate win'; break
                                w=targets(a,d,rule)
                                if not w: status='left narrow proof family, other wins unknown'; break
                                if len(w)==1:
                                    d=d|w
                                    continue
                                # Verify the engine itself completes a five after EACH possible
                                # single-target block, and that every other reply leaves a win.
                                for reply in sorted(w):
                                    end,_ = query(a,d|{reply})
                                    if end not in targets(a,d|{reply},rule):
                                        raise RuntimeError(f'failed to select available final five: {reply} / {end}')
                                status='certified fork and actual winning finishes'; break
                            row['cases'].append(dict(fixture=f,rule=rule,side=side,transform=transform,
                                move=moves[0], documented_proof_start=(moves[0] == tf(6,7)),
                                attack_trace=moves, continuation=status, wall_ms=wall))
            command('END')
        output['engines'].append(row)
    print(json.dumps(output,indent=2))
if __name__ == '__main__':
    main()
