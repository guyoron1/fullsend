"""trial.py <fullsend checkout> <trial dir> <part> <parts>: Auryn's picks for each patch -> out/<name>.json"""
import glob, gzip, json, os, subprocess, sys, time
repo, trial, part, parts = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
out = os.path.abspath("out"); os.makedirs(out, exist_ok=True)
def run(*a, ok=(0,), **k):
    r = subprocess.run(a, cwd=repo, capture_output=True, text=True, env={**os.environ, **k})
    if r.returncode not in ok: sys.exit(f"{a} -> {r.returncode}\n{r.stdout[-3000:]}\n{r.stderr[-3000:]}")
    return r
def commit(msg): run("git", "-c", "user.name=trial", "-c", "user.email=trial@example.invalid", "commit", "-qm", msg); return run("git", "rev-parse", "HEAD").stdout.strip()
def ingest(graph, sha): run("auryn", "ingest", "repo", ".", "--ref", sha, "--project-name", "fullsend", "--trigger", "manual", "--deep", "off", AURYN_GRAPH=graph)

# one empty Go function per scenario: Auryn only tracks tests that are functions in the code
L = json.load(gzip.open(f"{trial}/lines.json.gz")); runs = {}
for m in L.values():
    for block, shards in m.items():
        for s in shards: runs.setdefault(s, set()).add(block)
stub = "e2e/behaviour/auryn_scenarios_test.go"; ids = {s: f"{stub}::TestScenario_{s}" for s in sorted(runs)}
with open(f"{repo}/{stub}", "w") as f:
    f.write('package behaviour\n\nimport "testing"\n' + "".join(f'\nfunc TestScenario_{s}(t *testing.T) {{ t.Log("{s}") }}\n' for s in ids))
run("git", "add", stub); base = commit("scenarios")
prof = os.path.abspath("profiles"); os.makedirs(prof, exist_ok=True)
for s, blocks in runs.items(): open(f"{prof}/{s}.out", "w").write("mode: set\n" + "".join(b + " 1 1\n" for b in sorted(blocks)))
json.dump({ids[s]: f"{s}.out" for s in runs}, open(f"{prof}/manifest.json", "w")); open(f"{prof}/list.txt", "w").write("\n".join(ids.values()) + "\n")

run("auryn", "install", "-y", "--no-agents", "--backend", "local", "--trigger", "manual")
t = time.time(); ingest("base", base); print(f"graph {time.time() - t:.0f}s", flush=True)
r = run("auryn", "coverage", "ingest", "--manifest", f"{prof}/manifest.json", "--test-list", f"{prof}/list.txt", AURYN_GRAPH="base"); print(r.stdout, r.stderr[-1500:], flush=True)
for p in sorted(glob.glob(f"{trial}/patches/*.patch"))[part::parts]:
    name = os.path.basename(p)[:-6]; t = time.time()
    run("git", "checkout", "-q", "--detach", base); run("git", "apply", "--index", "--whitespace=nowarn", p); head = commit(name)
    run("auryn", "graph", "copy", "base", "case", "--replace"); ingest("case", head)
    r = run("auryn", "tests-for", "--base", base, "--head", head, "--json", "--test-list", f"{prof}/list.txt", ok=(0, 3), AURYN_GRAPH="case")
    open(f"{out}/{name}.json", "w").write(r.stdout)
    j = json.loads(r.stdout); print(name, f"{time.time() - t:.0f}s", "run_all", j.get("run_all"), "tests", len(j.get("tests") or {}), flush=True)
