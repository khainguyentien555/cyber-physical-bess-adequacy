"""Item 11: claim -> active artifact -> actual generator -> current source hash.
A passing test suite is not enough if the manuscript describes a different
formulation than the generator actually runs."""
import sys, os, json, hashlib

def sha(p): return hashlib.sha256(open(p, "rb").read()).hexdigest()[:16]

def test():
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    reg = json.load(open(os.path.join(root, "results", "current", "registry_v4.json")))
    problems = []

    # 1. no claimed result may be null in the active registry
    CLAIMED = ["recovery_certificate", "ac_certification_full", "ac_single_site_audit",
               "crossfeeder_latency_readiness_surface", "cost_sensitivity_and_value_of_latency"]
    for k in CLAIMED:
        if reg.get(k) is None:
            problems.append(f"registry_v4['{k}'] is null but is referenced by an analytical claim")

    # 2. the certificate artifact must exist and be produced by the JOINT implementation
    cert_p = os.path.join(root, "results", "current", "recovery_certificate.json")
    if not os.path.exists(cert_p):
        problems.append("recovery_certificate.json missing")
    else:
        c = json.load(open(cert_p))
        impl_f = c.get("_implementation")
        if not isinstance(impl_f, dict) or impl_f.get("certificate_module") != "src/recovery_certificate.py":
            problems.append("artifact _implementation missing/not structured (must be generator-emitted)")
        elif impl_f.get("certificate_module_sha256") != sha(os.path.join(root, "src", "recovery_certificate.py")):
            problems.append("_implementation certificate_module_sha256 stale")
        gs = c["_provenance"]["generator_script"]
        gp = os.path.join(root, gs)
        if not os.path.exists(gp):
            problems.append(f"declared generator {gs} does not exist")
        elif c["_provenance"]["generator_sha256"] != sha(gp):
            problems.append(f"generator hash stale for {gs}")
        mod = os.path.join(root, "src", "recovery_certificate.py")
        rec_mod = c["_provenance"].get("certificate_module_sha256") or \
                  c["_provenance"].get("source_signature", {}).get("src/recovery_certificate.py")
        if rec_mod != sha(mod):
            problems.append("certificate module hash stale")
        # generator and test must share ONE implementation
        gsrc = open(gp).read()
        tsrc = open(os.path.join(root, "tests", "test_recovery_certificate.py")).read()
        if "recovery_certificate import" not in gsrc:
            problems.append("generator does not import the shared certificate module")
        # STRICT: the test must IMPORT the production functions, and must NOT
        # duplicate the certificate by calling _build(readiness_lambda=True) itself.
        if "from recovery_certificate import" not in tsrc:
            problems.append("regression test does not import the production certificate module")
        if "readiness_lambda=True" in tsrc:
            problems.append("regression test duplicates certificate logic via _build(readiness_lambda=True)")
        # exactly ONE active function may implement the lambda-certificate semantics
        impl = []
        for sub in ("src", "tests"):
            dd = os.path.join(root, sub)
            for fn in os.listdir(dd):
                if fn.endswith(".py") and fn != os.path.basename(__file__):
                    t = open(os.path.join(dd, fn)).read()
                    if "readiness_lambda=True" in t:
                        impl.append(f"{sub}/{fn}")
        if impl != ["src/recovery_certificate.py"]:
            problems.append(f"lambda-certificate implemented in more than one active place: {impl}")
        # every P6b ablation row must be machine-linked to an artifact field
        REQUIRED_ROWS = ["baseline", "zero_backlog", "voltage_relax_0.10pu", "substation_x10",
                         "recovery_pch_x10", "branch_EVENT_only_x10",
                         "branch_RECOVERY_only_x10", "branch_BOTH_x10"]
        abl = c.get("IEEE33", {}).get("ablation", {})
        for row in REQUIRED_ROWS:
            if row not in abl:
                problems.append(f"P6b table row '{row}' has no artifact field")
        # 3. cross-feeder claim requires an IEEE69 artifact
        if not c.get("IEEE69", {}).get("sweep"):
            problems.append("cross-feeder recovery claim lacks an IEEE69 joint-certificate sweep")
        # 4. IEEE33 certificate must agree with the planner at every swept point
        for r in c["IEEE33"]["sweep"]:
            if not r.get("agree"):
                problems.append(f"certificate/planner disagree at Trec={r['Trec_min']}")

    # 5. retired implementations must not be in src/
    for retired in ("recovery_headroom.py", "run_recovery_deliverability_certificate.py"):
        if os.path.exists(os.path.join(root, "src", retired)):
            problems.append(f"retired implementation still active: src/{retired}")

    assert not problems, "CLAIM/ARTIFACT INCONSISTENCY:\n  " + "\n  ".join(problems)
    print("CLAIM-ARTIFACT CONSISTENCY PASS: registry has no null claimed results; certificate "
          "artifact produced by the shared joint module; generator+test share one implementation; "
          "IEEE69 sweep present; IEEE33 certificate agrees with planner at all swept points")

if __name__ == "__main__": test()
