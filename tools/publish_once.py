"""Manually refresh a public LEDHOT edition. Uses the remote main branch, never local data."""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

import requests

ROOT = Path(__file__).resolve().parents[1]
BJT = timezone(timedelta(hours=8))
WORKFLOW = ".github/workflows/publish.yml"


def repository(origin):
    match = re.fullmatch(r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)"
                         r"([A-Za-z0-9-]+/[A-Za-z0-9_.-]+?)(?:\.git)?/?", origin.strip())
    if not match or match[1].split("/")[1] in {".",".."}:
        raise ValueError("需要在有 GitHub origin 的 LEDHOT 仓库运行。")
    return match[1]


def github_repo():
    remote = subprocess.run(["git","remote","get-url","origin"], cwd=ROOT, check=True,
                            capture_output=True, timeout=12, text=True)
    return repository(remote.stdout)


class TemporaryReadError(RuntimeError):
    """Only transient reads are retried, never an unacknowledged POST."""


class Publisher:
    def __init__(self, repo):
        self.repo = repo
        self.api = "https://api.github.com/repos/"+repo
        self.actions = "https://github.com/"+repo+"/actions/workflows/publish.yml"
        self.http = requests.Session()
        self.http.trust_env = False
        self.http.headers.update({"User-Agent":"LEDHOT/1.0 (manual release verification)"})
        self.http.proxies.update(requests.utils.get_environ_proxies(self.api))

    def get(self, path):
        for attempt in range(3):
            try:
                response = self.http.get(self.api+path, timeout=(7,16),allow_redirects=False,
                                         headers={"Cache-Control":"no-cache"})
                if response.status_code != 200:
                    raise RuntimeError(f"GitHub 查询返回 HTTP {response.status_code}，请查看 {self.actions}")
                return response.json()
            except (requests.RequestException,ValueError):
                if attempt==2:
                    raise TemporaryReadError("读取 GitHub 超时，请查看 "+self.actions) from None
                time.sleep(2+attempt)

    def latest(self):
        return self.get("/actions/workflows/publish.yml/runs?per_page=10")["workflow_runs"]

    def preflight(self):
        repo = self.get("")
        if repo["full_name"].lower()!=self.repo.lower() or repo["private"] or repo["default_branch"]!="main":
            raise RuntimeError("只支持当前公开仓库的 main 分支。")
        flow = self.get("/actions/workflows/publish.yml")
        if flow["state"]!="active" or flow["path"]!=WORKFLOW:
            raise RuntimeError("发布流程没有启用，请查看 "+self.actions)
        return self.latest()

    def dispatch(self):
        if not shutil.which("gh"):
            raise RuntimeError("本机未找到 GitHub CLI。也可用网页手动运行 "+self.actions)
        # Submit via the owner's existing GitHub CLI login. No token in the app or its logs.
        try:
            result = subprocess.run(["gh","workflow","run","publish.yml","--ref","main","--repo",self.repo],
                                    cwd=ROOT, timeout=50, capture_output=True,
                                    env={**os.environ,"GH_PROMPT_DISABLED":"1"})
            return result.returncode==0
        except subprocess.TimeoutExpired:
            return False

    def start(self, recent):
        active=next((r for r in recent if r["status"]!="completed" and r["head_branch"]=="main"),None)
        if active:
            print("已有运行中的检查，先等待该次结果。",flush=True)
            return active["id"]
        before={r["id"] for r in recent}
        ok=self.dispatch()
        print("已请求手动运行。" if ok else "请求未确认，先检查服务器是否已收到。",flush=True)
        # A connection may fail *after* dispatch. A second POST could double-publish.
        for _ in range(5):
            time.sleep(4)
            for run in self.latest():
                if run["id"] not in before and run["event"]=="workflow_dispatch" and run["head_branch"]=="main":
                    return run["id"]
        raise RuntimeError("未能确认任务，未重复提交。请查看 "+self.actions)

    def wait(self, run_id):
        url=f"https://github.com/{self.repo}/actions/runs/{run_id}"
        print("查看任务",url,flush=True)
        previous=None
        deadline=time.monotonic()+20*60
        while time.monotonic()<deadline:
            try:
                run=self.get("/actions/runs/"+str(run_id))
            except TemporaryReadError:
                print("状态读取暂时失败，继续等待同一次任务。",flush=True)
                time.sleep(30)
                continue
            if run.get("path")!=WORKFLOW or run.get("head_branch")!="main":
                raise RuntimeError("任务与当前仓库的发布流程不匹配。")
            if run["status"]!=previous:
                print(run["event"],run["status"],flush=True)
                previous=run["status"]
            if run["status"]=="completed":
                if run["conclusion"]!="success":
                    raise RuntimeError("此次流程未成功，请查看 "+url)
                return run
            time.sleep(30)
        raise RuntimeError("云端尚未完成，未取消任务。可稍后运行 --watch "+str(run_id))

    def confirm(self, run, site):
        started=datetime.fromisoformat(run["created_at"])
        for _ in range(4):
            try:
                response=self.http.get(site+"api/v1.json", params={"check":int(time.time())},
                                       timeout=(7,20),allow_redirects=False)
                page=response.json()
                stamp=datetime.fromisoformat(page["updated"])
                if (response.status_code==200 and page.get("offline") is False and
                        page["repo"].casefold()==("https://github.com/"+self.repo).casefold() and page["events"]):
                    if stamp>=started and page.get("publication",{}).get("run")==run["html_url"]:
                        print("公网版已核对",stamp.astimezone(BJT).strftime("%Y-%m-%d %H:%M 北京时间"),site)
                        missing=[s["name"] for s in page["sources"] if s["status"] not in {"ok","paused"}]
                        if missing:
                            print("未完整读取的信源　"+"、".join(missing))
                        return True
                    if run["event"]=="schedule":
                        print("定时检查已完成，未确认出现更新的版本。",site)
                        return False
            except (requests.RequestException,KeyError,ValueError,TypeError,AttributeError):
                pass
            time.sleep(5)
        raise RuntimeError("工作流成功，暂时无法确认网站更新时间，请核对 "+site)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--publish",action="store_true",help="manually run the existing remote workflow once")
    group.add_argument("--watch",type=int,help="check a previous run without dispatching a new one")
    args=parser.parse_args()
    repo=github_repo()
    pub=Publisher(repo)
    print("当前仓库",repo,flush=True)
    try:
        if args.watch:
            run_id=args.watch
        else:
            recent=pub.preflight()
            if not args.publish:
                for run in recent[:4]:
                    print(run["created_at"],run["event"],run["status"],run["conclusion"] or "-",run["id"])
                print("只读检查完成。",pub.actions)
                return
            run_id=pub.start(recent)
        run=pub.wait(run_id)
        owner,name=repo.split("/")
        default=f"https://{owner.lower()}.github.io/"+("" if name.lower()==owner.lower()+".github.io" else name+"/")
        site=(os.environ.get("SITE_URL") or default).rstrip("/")+"/"
        if not re.fullmatch(r"https://[a-zA-Z0-9.-]+/[\w./-]*",site):
            raise ValueError("需要 HTTPS 的 SITE_URL。")
        if not pub.confirm(run,site):
            sys.exit(2)
    finally:
        pub.http.close()


if __name__=="__main__":
    try:
        main()
    except (RuntimeError,ValueError,KeyError,subprocess.SubprocessError,OSError) as exc:
        sys.exit(str(exc) if isinstance(exc,(RuntimeError,ValueError)) else "运行条件或网络异常，请查 GitHub Actions。")
