"""Approved GitHub issue operations only; tokens stay in the Windows service."""
from __future__ import annotations
from dataclasses import dataclass
import hashlib
import json
import re
import urllib.error
import urllib.request

REPO = re.compile(r"[a-zA-Z0-9_.-]{1,100}/[a-zA-Z0-9_.-]{1,100}\Z")
ISSUE_URL = re.compile(r"https://github\.com/([a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+)/issues/([1-9][0-9]*)\Z")


class IssueError(RuntimeError):
    def __init__(self, message, *, uncertain=False):
        super().__init__(message)
        self.uncertain = uncertain


@dataclass(frozen=True)
class Issue:
    number: int
    url: str
    body_sha256: str


def issue_payload(utterance: str, job_id: str) -> tuple[str, str]:
    """Exact Issue title and body; previews and create() share this."""
    title="MASAL: "+re.sub(r"\s+"," ",utterance).strip()[:95]
    # The raw transcript stays plain quoted text. Exact issue body is checked
    # by the approved handoff, not later comments.
    request="\n".join("> "+x for x in utterance[:1600].splitlines())
    request=request.replace("@","＠")
    body=("# Onaylanmış görev\n\n"+request+
          "\n\nKonuşma çözümü kullanıcı tarafından sesli onaylandı. Başka iş veya yayın yetkisi vermez.\n"+
          f"\n<!-- masal-job:{job_id} -->\n")
    return title.replace("@","＠"),body


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class GithubIssueRegister:
    def __init__(self, secret: str):
        if len(secret)<24 or not re.fullmatch(r"[a-zA-Z0-9_]+",secret):
            raise ValueError("Set a properly scoped MASAL_GITHUB_TOKEN")
        self.http=urllib.request.build_opener(urllib.request.ProxyHandler({}),_NoRedirect())
        self.headers={"Authorization":"Bearer "+secret,"Accept":"application/vnd.github+json",
                      "Content-Type":"application/json","User-Agent":"MASAL-AI",
                      "X-GitHub-Api-Version":"2022-11-28"}

    def _request(self,repo,post=None):
        if not isinstance(repo,str) or not REPO.fullmatch(repo):
            raise IssueError("invalid configured repo")
        url=f"https://api.github.com/repos/{repo}"
        if post is not None:url+="/issues"
        data=None if post is None else json.dumps(post,ensure_ascii=False).encode("utf8")
        try:
            with self.http.open(urllib.request.Request(url,data=data,headers=self.headers),timeout=8) as res:
                return json.loads(res.read(220_000))
        except urllib.error.HTTPError as e:
            raise IssueError(f"GitHub returned {e.code}",uncertain=post is not None and e.code>=500) from e
        except (OSError,ValueError,urllib.error.URLError) as e:
            raise IssueError("GitHub not reachable or returned invalid response",uncertain=post is not None) from e

    def public(self,repo):
        r=self._request(repo)
        if str(r.get("full_name","")).casefold()!=repo.casefold() or not r.get("has_issues") or r.get("archived"):
            raise IssueError("repo unavailable or issues disabled")
        visibility=r.get("visibility")
        if visibility not in ("public","private","internal"):
            raise IssueError("repo visibility unknown")
        return visibility=="public"

    def create(self,repo,utterance,job_id):
        title,body=issue_payload(utterance,job_id)
        receipt=self._request(repo,{"title":title,"body":body})
        url=receipt.get("html_url")
        m=ISSUE_URL.fullmatch(url) if isinstance(url,str) else None
        if not m or m[1].casefold()!=repo.casefold() or receipt.get("number")!=int(m[2]):
            raise IssueError("Issue may have been created, but the receipt is invalid",uncertain=True)
        return Issue(int(m[2]),url,hashlib.sha256(body.encode("utf8")).hexdigest())
