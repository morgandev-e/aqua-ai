"""Read-only, bounded smoke checks; never a substitute for testing hardware."""
import copy
import hashlib
import json
from html.parser import HTMLParser
from catalog import ROOT
from public_assets import PUBLIC
import merger
import securities
import monte_carlo
import market_risk
import portfolio_quant
import portfolio_lab
import validation_lab
import strategy_lab

class References(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paths = []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        value = attrs.get("src") if tag == "script" else attrs.get("href") if tag == "link" else None
        if value:
            self.paths.append(value)

def scan(root=ROOT):
    records = {}
    for name in PUBLIC:
        file = root / name
        if file.resolve() != file or not file.is_file() or file.stat().st_size > 12_000_000:
            raise ValueError("Missing, linked or oversized public asset: " + name)
        data = file.read_bytes()
        records[name] = {"bytes":len(data), "sha256":hashlib.sha256(data).hexdigest()}
    parser = References()
    parser.feed((root / "index.html").read_text())
    if not parser.paths or any(path not in records for path in parser.paths):
        raise ValueError("HTML references an unlisted asset.")
    return {"assets": records, "html_references": sorted(set(parser.paths))}

def verify(inventory, root=ROOT):
    import capabilities
    from skills import ROLES, MODEL_STEPS
    if set(inventory["assets"]) != set(PUBLIC):
        raise ValueError("Asset inventory mismatch.")
    for name, expected in inventory["assets"].items():
        file = root / name
        if file.resolve()!=file or not file.is_file() or file.stat().st_size != expected["bytes"]:
            raise ValueError("Asset changed: "+name)
        with file.open("rb") as stream:
            digest = hashlib.sha256()
            for chunk in iter(lambda:stream.read(65536), b""):
                digest.update(chunk)
        if digest.hexdigest()!=expected["sha256"]:
            raise ValueError("Asset changed: "+name)
    if scan(root)!=inventory:
        raise ValueError("Release inventory changed.")
    capabilities.validate_registry(ROLES, MODEL_STEPS)
    if len(ROLES)!=208:
        raise ValueError("Operation count changed.")
    d=merger.parse(json.dumps(merger.EXAMPLE))
    a=merger.primary(d)
    if merger.verify(d,merger.intake(d),a)["status"]!="verified" or a["scenarios"][1]["recurring"]["eps"]!="2.290472":
        raise ValueError("Merger golden check failed.")
    bad=copy.deepcopy(merger.EXAMPLE)
    bad["target"]["currency"]="EUR"
    try:
        merger.parse(json.dumps(bad))
    except ValueError as e:
        if "Currency mismatch" not in str(e): raise
    else:
        raise ValueError("Currency guard failed.")
    bond=securities.bond(securities.BOND);option=securities.options(securities.OPTION)
    securities.verify("bond_valuation",securities.BOND,bond);securities.verify("options_pricing",securities.OPTION,option)
    if abs(bond["price"]-1044.9129250312)>1e-6 or abs(option["call"]-10.4505835722)>1e-6:raise ValueError("Security valuation golden check failed.")
    try:securities.parse("options_pricing",json.dumps(dict(securities.OPTION,quoted_call="20",quoted_put="5.57")))
    except ValueError as e:
        if "Put-call parity mismatch" not in str(e):raise
    else:raise ValueError("Option parity guard failed.")
    simulation=monte_carlo.simulate(dict(monte_carlo.EXAMPLE,paths=10000))
    if monte_carlo.verify(dict(monte_carlo.EXAMPLE,paths=10000),simulation)["convergence"]!="within_4se":raise ValueError("Seeded Monte Carlo smoke check failed.")
    r=market_risk.risk(market_risk.EXAMPLES["normal_risk"])
    if abs(r["var"]-23263.4787404084)>1e-6 or abs(r["expected_shortfall"]-26652.1422034581)>1e-6:raise ValueError("Normal risk golden check failed.")
    for kind,d in market_risk.EXAMPLES.items():market_risk.verify(kind,d,market_risk.CALC[kind](d))
    q=portfolio_quant.EXAMPLES["efficient_frontier"];a=portfolio_quant.frontier(q)
    portfolio_quant.verify("efficient_frontier",q,a)
    if a["global_minimum"]["weights_pct"]!=[87.5,12.5]:raise ValueError("Frontier golden check failed.")
    lab=portfolio_lab.EXAMPLES["portfolio_backtest"];b=portfolio_lab.backtest(lab)
    portfolio_lab.verify("portfolio_backtest",lab,b)
    if abs(b["strategies"]["benchmark"]["ending_capital"]-104896.95939372142)>1e-6:raise ValueError("Backtest golden check failed.")
    for kind,d in validation_lab.EXAMPLES.items():
        a=validation_lab.analyze(kind,d);validation_lab.verify(kind,d,a)
    for kind,d in strategy_lab.EXAMPLES.items():
        a=strategy_lab.analyze(kind,d);strategy_lab.verify(kind,d,a)
    return {"strategy_lab":"verified","validation_lab":"verified","backtest":"verified","frontier":"verified","normal_risk":"verified","derivatives":"verified","monte_carlo":"verified","bond_price":"1044.912925","option_call":"10.450584","bad_parity":"rejected","status":"verified","assets":len(PUBLIC),"operations":len(ROLES),"merger_eps":"2.290472","currency_mismatch":"rejected","physical_devices":"not tested"}

def step(name,body,inputs):
    if body.strip().lower()!="run": raise ValueError("Use release-check: run.")
    if name=="release_scan": return json.dumps(scan(),sort_keys=True)
    inventory=json.loads(inputs["release_scan"])
    result=verify(inventory)
    if name=="release_verify": return json.dumps(result,sort_keys=True)
    if name=="release_report":
        if json.loads(inputs["release_verify"])!=result: raise ValueError("Verification changed.")
        return (f"Release smoke checks: verified\n{result['assets']} public assets checked; {result['operations']} callable operation contracts aligned.\n"
                "Merger recurring EPS: 2.290472; mismatched currency rejected.\n"
                "Bond price: 1044.912925; European call: 10.450584; mismatched parity rejected.\n"
                "Seeded Monte Carlo: verified against analytic reference.\n"
                "Normal VaR/ES, forward and swap: verified.\n"
                "Two-asset efficient frontier: verified.\n"
                "Chronological portfolio backtest, validation and fee-aware strategy diagnostics: verified.\n"
                "Physical iPhone/iPad: NOT TESTED. Follow PHYSICAL-DEVICE-CHECKLIST.md. "
                "This checks the release, not every operation's numerical correctness or device compatibility.")
    raise ValueError("Unknown release step.")
