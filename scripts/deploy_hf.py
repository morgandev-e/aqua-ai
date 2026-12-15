#!/usr/bin/env python3
"""Deploy (or redeploy) Aqua Core to the private Hugging Face Docker Space morganaiwork/aqua-core.

    bash scripts/deploy_hf.sh            # stage -> secret scan -> create Space if needed -> set secrets -> upload
    bash scripts/deploy_hf.sh --dry-run  # stage and scan only, upload nothing

Reads HF_TOKEN and the API keys from environment variables and the admin code from ADMIN_CODE_FILE.
Prints names and counts only, never a value. Free hardware only (cpu-basic); stops if anything else is reported.
"""
import argparse, fnmatch, os, re, secrets, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPACE = "morganaiwork/aqua-core"
ADMIN_CODE_FILE = Path(os.environ.get("ADMIN_CODE_FILE", "/workspace/aqua-reports/hf-space/ADMIN_CODE.secret"))
GITLEAKS = os.environ.get("GITLEAKS", "/workspace/aqua-tools/gitleaks")
# Space secrets set from the environment of whoever deploys (only those that are present)
SECRET_ENV = ["FIREBASE_SERVICE_ACCOUNT_JSON", "GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY",
              "TAVILY_API_KEY", "FINNHUB_API_KEY", "ALPHAVANTAGE_API_KEY", "ODDS_API_KEY"]
# Same exclusions as .dockerignore, plus git metadata
EXCLUDE = [".git/*", ".gitignore", "results/*", "*.db", "*.db-*", "*.log", "*.env", ".env*", "*.pem", "*.key",
           "*.secret", "ADMIN_CODE*", "*service-account*.json", "*serviceAccount*.json", "__pycache__/*", "*.pyc"]
PATTERNS = {
    "google_api_key": r"AIza[0-9A-Za-z_\-]{30,}", "groq_key": r"gsk_[0-9A-Za-z]{20,}",
    "openrouter_key": r"sk-or-[0-9A-Za-z\-]{20,}", "openai_style": r"\bsk-[A-Za-z0-9]{32,}",
    "tavily_key": r"tvly-[0-9A-Za-z\-]{10,}", "github_token": r"\bgh[pousr]_[0-9A-Za-z]{30,}",
    "hf_token": r"\bhf_[A-Za-z0-9]{30,}", "private_key_json": r"\"private_key\"\s*:",
    "pem_private_key": r"BEGIN [A-Z ]*PRIVATE KEY", "service_account_json": r"\"type\"\s*:\s*\"service_account\"",
}


def stage():
    """Copy exactly what git tracks (minus exclusions) into a temp folder; README gets the Space front matter."""
    out = Path(tempfile.mkdtemp(prefix="aqua-hf-stage-"))
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\n")
    for f in files:
        if not f or any(fnmatch.fnmatch(f, p) for p in EXCLUDE) or not (ROOT / f).is_file():
            continue
        (out / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / f, out / f)
    shutil.copy2(ROOT / "deploy/hf/README.md", out / "README.md")
    return out


def admin_code():
    if not ADMIN_CODE_FILE.exists():
        ADMIN_CODE_FILE.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(ADMIN_CODE_FILE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as fh:
            fh.write(secrets.token_urlsafe(36) + "\n")
        print("Created a new admin code file (value not shown):", ADMIN_CODE_FILE)
    os.chmod(ADMIN_CODE_FILE, 0o600)
    return ADMIN_CODE_FILE.read_text().strip()


def scan(folder, code):
    """Fail if any real secret value or key pattern is in the files about to be sent. Names only."""
    needles = {n: os.environ[n] for n in SECRET_ENV + ["HF_TOKEN"] if len(os.environ.get(n, "")) >= 8}
    needles["ADMIN_CODE"] = code
    hits = []
    count = 0
    for p in folder.rglob("*"):
        if not p.is_file():
            continue
        count += 1
        text = p.read_bytes().decode("utf8", "ignore")
        rel = p.relative_to(folder).as_posix()
        hits += ["%s contains the value of %s" % (rel, n) for n, v in needles.items() if v in text]
        hits += ["%s:%d matches %s" % (rel, text.count("\n", 0, m.start()) + 1, k)
                 for k, pat in PATTERNS.items() for m in re.finditer(pat, text)]
    print("Own scan: %d files, %d needles, %d findings" % (count, len(needles), len(hits)))
    if Path(GITLEAKS).exists():
        r = subprocess.run([GITLEAKS, "detect", "--no-git", "--source", str(folder), "--redact", "--no-banner"],
                           capture_output=True, text=True)
        print("gitleaks (staged files): exit", r.returncode, "-", "clean" if r.returncode == 0 else "FINDINGS")
        if r.returncode:
            hits.append("gitleaks reported findings (run it manually with --redact)")
    if hits:
        sys.exit("STOPPING, nothing uploaded:\n" + "\n".join(hits[:20]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    code = admin_code()
    folder = stage()
    print("Staged", sum(1 for p in folder.rglob("*") if p.is_file()), "files at commit", sha, "(uncommitted changes present)" if dirty else "")
    scan(folder, code)
    if args.dry_run:
        print("Dry run: nothing uploaded. Staged folder:", folder)
        return
    from huggingface_hub import HfApi
    api = HfApi(token=os.environ["HF_TOKEN"])
    # private Docker Space; no hardware argument, so it is the free cpu-basic default
    api.create_repo(SPACE, repo_type="space", space_sdk="docker", private=True, exist_ok=True)
    api.add_space_secret(SPACE, "AQUA_ADMIN_CODE", code)
    done = ["AQUA_ADMIN_CODE"]
    for name in SECRET_ENV:
        if os.environ.get(name):
            api.add_space_secret(SPACE, name, os.environ[name])
            done.append(name)
    print("Space secrets set (names only):", ", ".join(done))
    info = api.space_info(SPACE)
    runtime = api.get_space_runtime(SPACE)
    hw = str(getattr(runtime, "hardware", None) or "cpu-basic").lower()
    if not info.private or "cpu-basic" not in hw or getattr(runtime, "storage", None):
        sys.exit("STOPPING: Space is not private/cpu-basic/storage-free (private=%s hardware=%s storage=%s)" % (info.private, hw, getattr(runtime, "storage", None)))
    api.upload_folder(repo_id=SPACE, repo_type="space", folder_path=str(folder), delete_patterns=["*"],
                      commit_message="Deploy from morgandev-e/aqua-ai@" + sha)
    shutil.rmtree(folder, ignore_errors=True)
    print("Uploaded. Space: https://huggingface.co/spaces/" + SPACE, "| private:", info.private, "| hardware:", hw)


if __name__ == "__main__":
    main()
