#!/usr/bin/env python3
"""Local, explicit-consent development worker. Python 3.10+, git, gh, agent CLI."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT.parent / (ROOT.name + "-runner-state")
REPO = "ARH-Astro-Research-Hub/astrolabs-servicesite"
LIMIT = re.compile(r"usage limit|rate.limit|quota exceeded|out of credits|hit your limit|limit reached|usage exhausted|too many requests|insufficient.quota|credit balance", re.I)
ID = re.compile(r"^[AB][0-9]+$")
DENY_ENV = re.compile(r"^(OPENAI_|ANTHROPIC_|CLAUDE_CODE_USE_|AWS_|GOOGLE_|AZURE_|XAI_|GROQ_|VEDASTRO_|DATABASE_URL$)", re.I)

def run(args, cwd=ROOT, env=None, check=True):
    p = subprocess.run(args, cwd=cwd, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if check and p.returncode:
        raise RuntimeError(f"{args[0]} failed ({p.returncode}); inspect local CLI output")
    return p

def git(*args, cwd=ROOT):
    return run(["git", *args], cwd).stdout.strip()

def gh(*args, cwd=ROOT):
    return run(["gh", *args, "--repo", REPO], cwd).stdout.strip()

def queue():
    git("fetch", "origin", "main")
    return json.loads(git("show", "origin/main:engineering/tasks/queue.json"))["tasks"]

def approved(task):
    return task.get("approved") is True and ID.fullmatch(task["id"]) and task["agent"] in ("codex", "claude")

def prs(task):
    return json.loads(gh("pr", "list", "--state", "all", "--head", "dev/" + task["id"].lower(),
                         "--json", "number,state,url,mergedAt", "--limit", "20"))

def merged(task):
    return any(p["state"] == "MERGED" for p in prs(task))

def env_for_agent():
    # Remove common direct-API/cloud billing credentials and provider overrides.
    # This is NOT proof of subscription auth: verify CLI settings and extra usage manually.
    return {k:v for k,v in os.environ.items() if not DENY_ENV.search(k)}

def setup_check(agent):
    run(["gh", "auth", "status"])
    env = env_for_agent()
    run([agent, "--version"], env=env)
    if agent == "codex":
        status = run(["codex", "login", "status"], env=env).stdout.lower()
        if "chatgpt" not in status:
            raise RuntimeError("Codex must be logged in with ChatGPT, not API key")
    else:
        status = run(["claude", "auth", "status"], env=env).stdout
        try:
            obj = json.loads(status)
            if not obj.get("loggedIn") or str(obj.get("authMethod","")).lower() not in ("claude.ai","claudeai","oauth") or str(obj.get("subscriptionType","")).lower() not in ("pro","max","team","enterprise"):
                raise ValueError()
        except (ValueError, TypeError):
            raise RuntimeError("Cannot confirm Claude subscription login. Check claude auth status and CLI version.")
    return env

def state_path(agent):
    return STATE / (agent + ".json")

def save(agent, **data):
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    p = state_path(agent)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2))
    os.chmod(tmp, 0o600)
    tmp.replace(p)

def execute(task, env, minutes):
    tid, agent = task["id"], task["agent"]
    branch = "dev/" + tid.lower()
    folder = ROOT.parent / (ROOT.name + "-" + tid.lower())
    base = git("rev-parse", "origin/main")
    if folder.exists() or run(["git","show-ref","--verify","--quiet","refs/heads/"+branch],check=False).returncode == 0:
        raise RuntimeError(f"Existing worktree/branch for {tid}; inspect and finish manually, never overwrite")
    git("worktree", "add", "-b", branch, str(folder), base)
    spec = git("show", f"{base}:engineering/tasks/{tid}.md")
    allowed = task["paths"]
    prompt = (
        "Read AGENTS.md and CLAUDE.md if applicable. Implement only the approved task below. "
        "Write actual code and docs/handoffs/"+tid+".md with manual instructions, checks, limitations. "
        "Do not commit, push, open PRs, change git config, access secrets, call live AI/provider APIs, "
        "deploy, or modify outside the listed paths. Do not install paid services. "
        "Stop on usage limits, permission blockers or ambiguous conventions. "
        "Return a concise completion summary; if incomplete say BLOCKED. "
        "Allowed paths: "+json.dumps(allowed)+"\n\n"+spec
    )
    cmd = (["codex","-a","never","exec","--sandbox","workspace-write","--json",prompt]
           if agent=="codex" else
           ["claude","-p",prompt,"--output-format","json","--permission-mode","acceptEdits",
            "--allowedTools","Read","Edit","Write","Glob","Grep","--disallowedTools","Bash","WebFetch","WebSearch"])
    save(agent, task=tid, status="running", worktree=str(folder), base=base)
    try:
        p = subprocess.run(cmd,cwd=folder,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=minutes*60)
    except subprocess.TimeoutExpired:
        save(agent,task=tid,status="timeout; inspect worktree",worktree=str(folder))
        raise RuntimeError("Time budget reached; worktree preserved")
    output = p.stdout + "\n" + p.stderr
    # Do not persist agent transcripts; they may contain private data.
    if p.returncode or LIMIT.search(output) or re.search(r"\bBLOCKED\b", output):
        save(agent,task=tid,status="usage limit or incomplete; inspect worktree",worktree=str(folder))
        raise RuntimeError("Agent stopped or reported a blocker; no commit/PR created")
    if git("rev-parse","HEAD",cwd=folder)!=base or git("branch","--show-current",cwd=folder)!=branch:
        raise RuntimeError("Unexpected agent git changes; inspect manually")
    raw=run(["git","status","--porcelain=v1","-z","--untracked-files=all"],cwd=folder).stdout
    entries=raw.split("\0")
    paths=[]
    for e in entries:
        if not e: continue
        if len(e)<4 or "R" in e[:2] or "C" in e[:2]:
            raise RuntimeError("Unexpected rename/copy; inspect manually")
        paths.append(e[3:])
    def permitted(p):
        return any(p==a or (a.endswith("/") and p.startswith(a)) for a in allowed)
    handoff="docs/handoffs/"+tid+".md"
    if not paths or handoff not in paths or not any(p.startswith("backend/") or p.startswith("frontend/") for p in paths):
        raise RuntimeError("Missing implementation or handoff; inspect manually")
    for p in paths:
        if not permitted(p) or re.search(r"(^|/)(\.env($|\.(?!example$))|.*\.(pem|key)$|credentials[^/]*$)",p,re.I) or (folder/p).is_symlink():
            raise RuntimeError("Unexpected or sensitive path; inspect manually: "+p)
    git("add","--",*paths,cwd=folder)
    git("diff","--cached","--check",cwd=folder)
    # Lightweight syntax check without importing app or invoking live providers.
    import ast
    for p in paths:
        if p.endswith(".py") and (folder/p).is_file():
            ast.parse((folder/p).read_text(),filename=p)
    git("commit","-m",f"feat: {tid} {task['title']}",cwd=folder)
    git("push","-u","origin",branch,cwd=folder)
    url=gh("pr","create","--base","main","--head",branch,"--title",f"{tid}: {task['title']}",
           "--body",f"Automated development submission. Founder manual acceptance required.\n\nSee {handoff}. No automatic merge.",cwd=folder)
    save(agent,task=tid,status="awaiting manual acceptance",pr=url,worktree=str(folder))
    print(url,flush=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=["start","status","plan"])
    parser.add_argument("--agent",required=True,choices=["codex","claude"])
    parser.add_argument("--minutes",type=int,default=90)
    parser.add_argument("--confirm-subscription",action="store_true",help="Confirm extra paid usage is disabled and CLI uses your subscription.")
    args=parser.parse_args()
    if args.minutes<1 or args.minutes>240: parser.error("minutes must be 1..240")
    if args.command=="status":
        p=state_path(args.agent)
        print(p.read_text() if p.exists() else "No local run recorded")
        return
    tasks=queue()
    candidates=[]
    for task in tasks:
        if not approved(task) or task["agent"]!=args.agent: continue
        if prs(task): continue  # Never overwrite or repeat a submitted task.
        deps=task.get("depends_on",[])
        if all(any(x["id"]==d and merged(x) for x in tasks) for d in deps):
            candidates.append(task)
    if args.command=="plan":
        print(json.dumps(candidates,indent=2));return
    if not args.confirm_subscription: parser.error("Verify subscription login and disable extra usage, then pass --confirm-subscription")
    if not candidates:
        print("No approved unsubmitted tasks with merged dependencies");return
    STATE.mkdir(mode=0o700,parents=True,exist_ok=True)
    lock=STATE/(args.agent+".lock")
    try:
        lock.mkdir()
    except FileExistsError:
        raise RuntimeError("Worker lock exists; verify no process is running before removing it")
    try:
        env=setup_check(args.agent)
        # One task per invocation: owner acceptance is the next gate.
        execute(candidates[0],env,args.minutes)
    finally:
        lock.rmdir()

if __name__=="__main__":
    try:
        main()
    except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as e:
        print("STOP:",e,file=sys.stderr)
        sys.exit(1)

