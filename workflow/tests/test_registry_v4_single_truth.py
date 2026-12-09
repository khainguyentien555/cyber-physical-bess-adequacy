"""Provenance closure: registry_v4.json is the ONLY active registry; the old
mixed-lineage registry.json must be archived, not active; margin must be 0.99
everywhere in the active registry."""
import sys, os, json
def test():
    here=os.path.dirname(__file__); root=os.path.join(here,"..")
    active=os.path.join(root,"results","current","registry_v4.json")
    assert os.path.exists(active), "registry_v4.json must exist in results/current/"
    old_active=os.path.join(root,"results","registry.json")
    assert not os.path.exists(old_active), "old mixed-lineage results/registry.json must NOT be active (should be archived)"
    archived=os.path.join(root,"archive","pre_v4_registries","registry_mixed_lineage.json")
    assert os.path.exists(archived), "old registry must be preserved in archive, not deleted"
    reg=json.load(open(active))
    assert reg["_meta"]["ac_branch_margin"]==0.99, "registry_v4 margin must be 0.99"
    assert reg["_meta"]["single_truth_set"]==True
    print("REGISTRY_V4 SINGLE TRUTH PASS: registry_v4.json active, old registry archived, margin=0.99")
if __name__=="__main__": test()
