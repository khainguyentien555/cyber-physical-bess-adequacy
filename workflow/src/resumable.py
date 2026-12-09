"""
resumable.py
Checkpointed execution for long generators under a per-command time limit.

A generator declares an ordered list of deterministic tasks. Each invocation runs
as many unfinished tasks as fit in the time budget, storing every task result in
results/.partial/<artifact>.partial.json. The checkpoint records the SHA-256 of
the generator, the planner, the certificate module, the scenario code and the
configuration; if any of them changes between invocations the checkpoint is
discarded and the run restarts, so an artifact can never mix results from two
code versions. When all tasks are done the generator assembles the artifact
itself and the checkpoint is deleted. Nothing is edited by hand.
"""
import json, os, time, hashlib, datetime

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEPS = ["src/robust_planner_v3.py", "src/recovery_certificate.py", "src/scenario.py",
        "src/network_loader.py", "src/ac_powerflow.py", "src/ac_certify_v3.py",
        "src/build_scenario.py", "config/config.yml", "config/cost_model.yml"]


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]


class Resumable:
    def __init__(self, artifact, generator, budget_s=225, extra_deps=()):
        """extra_deps: helper modules the generator imports; they join the signature."""
        self.artifact, self.generator, self.budget = artifact, generator, budget_s
        self.t0 = time.time()
        self.sig = {p: sha(os.path.join(ROOT, p)) for p in [generator] + list(extra_deps) + DEPS
                    if os.path.exists(os.path.join(ROOT, p))}
        os.makedirs(os.path.join(ROOT, "results", ".partial"), exist_ok=True)
        self.path = os.path.join(ROOT, "results", ".partial", f"{artifact}.partial.json")
        self.state = {"signature": self.sig, "done": {}, "invocations": 0}
        if os.path.exists(self.path):
            st = json.load(open(self.path))
            if st.get("signature") == self.sig:
                self.state = st
            else:
                print("  checkpoint signature changed: restarting from scratch")
        self.state["invocations"] += 1

    def run(self, tasks):
        """tasks: ordered list of (key, zero-argument callable returning JSON data)."""
        keys = [k for k, _ in tasks]
        assert len(keys) == len(set(keys)), "duplicate task keys"
        for k, fn in tasks:
            if k in self.state["done"]:
                continue
            if time.time() - self.t0 > self.budget:
                break
            t = time.time()
            self.state["done"][k] = fn()
            json.dump(self.state, open(self.path, "w"))
            print(f"  task {k} done ({time.time()-t:.0f}s)", flush=True)
        n_done = sum(1 for k in keys if k in self.state["done"])
        print(f"  progress {n_done}/{len(keys)} tasks, invocation {self.state['invocations']}")
        json.dump(self.state, open(self.path, "w"))
        return n_done == len(keys)

    def get(self, key):
        return self.state["done"][key]

    def finalize(self, obj, n_tasks):
        gen = json.load(open(os.path.join(ROOT, "results", "generated_scenario.json")))
        obj["_provenance"] = {
            "config_sha256": gen["_config_sha256"][:16],
            "planner_sha256": self.sig.get("src/robust_planner_v3.py"),
            "generator_script": self.generator,
            "generator_sha256": self.sig[self.generator],
            "source_signature": self.sig,
            "execution": {"mode": "resumable checkpointed", "tasks": n_tasks,
                          "invocations": self.state["invocations"]},
            "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat()}
        out = os.path.join(ROOT, "results", "current", f"{self.artifact}.json")
        json.dump(obj, open(out, "w"), indent=2)
        os.remove(self.path)
        print(f"  COMPLETE: wrote results/current/{self.artifact}.json")
