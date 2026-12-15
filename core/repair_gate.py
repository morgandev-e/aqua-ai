"""Conservative combined evidence gate for a submitted candidate repair.
This is a review decision, never an authorization to patch or deploy.
"""
import regression as rg

def static_review(data):
    delta=rg.changes(data)
    try:
        before=rg.analyze(data["before"])
        after=rg.analyze(data["after"])
        result=rg.compare(data,delta,before,after)
        rg.verify(data,delta,before,after,result)
    except ValueError:
        return dict(state="unavailable",risks=0,examples=[],total_signals=0)
    # Signals are potential hazards, not proof of new runtime failures.
    risk_kinds={"syntax_failure","syntax_blocked","declaration_removed",
                "declaration_shape","ambiguous_declaration","import_change",
                "unmatched_finding"}
    risks=[dict(path=s["path"],kind=s["kind"]) for s in result["signals"]
           if s["kind"] in risk_kinds]
    risks.extend(dict(path=c["path"],kind="call_site_regression")
                 for c in result["call_site_review"]["findings"])
    risks.extend(dict(path=g[0],kind="new_cycle_group") for g in result["new_cycle_groups"])
    return dict(state="reviewed",risks=len(risks),examples=risks[:6],
                total_signals=len(result["signals"]))

def assess(data,behavior):
    delta=rg.changes(data)
    changed=set(delta["added"]+delta["modified"]+delta["removed"])
    contracted={c["path"] for c in data["contracts"]}
    uncovered=sorted(changed-contracted)
    static=static_review(data)
    changes=behavior["changes"]
    after=behavior["versions"]["after"]
    if after["fail"]:
        decision="reject_supplied_case_failure"
    elif static["risks"]:
        decision="review_static_risk"
    elif static["state"]!="reviewed" or changes["inconclusive"] or after["inconclusive"]:
        decision="inconclusive"
    elif uncovered or delta["external_changed"]:
        decision="review_uncovered_changes"
    elif not changes["improved"]:
        decision="no_reproduced_fix"
    else:
        decision="improvement_on_supplied_cases"
    return dict(decision=decision,static=static,uncovered_changed_files=uncovered,
                external_changed=delta["external_changed"])
