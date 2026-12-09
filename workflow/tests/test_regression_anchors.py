"""Frozen regression anchors: rerun must reproduce these or halt."""
import sys, json, numpy as np
sys.path.insert(0,'src')
from network_loader import load_feeders
from ac_powerflow import ac_pf

def test_anchors():
    f33,f69=load_feeders('data')
    r33=ac_pf(f33,-f33.Pd,-f33.Qd)
    r69=ac_pf(f69,-f69.Pd,-f69.Qd)
    assert abs(f33.Pd.sum()-3.715)<1e-3, "A3 33-bus load"
    assert abs(r33['loss_MW']-0.2027)<1e-3, "A1 33-bus loss"
    assert abs(r69['loss_MW']-0.2250)<1e-3, "A2 69-bus loss"
    assert r33['finite'] and r69['finite'], "NaN guard"
    print("ALL REGRESSION ANCHORS PASS")

if __name__=="__main__":
    test_anchors()
