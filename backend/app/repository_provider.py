import asyncio
import json
from datetime import datetime, timezone
from typing import List, Optional
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from app.config import get_settings
from app.models import RepositoryChange, RepositoryChangesResponse, RepositoryDiffResponse

GITHUB_API = "https://api.github.com"
GITHUB_RAW = "https://github.com"
REQUEST_TIMEOUT = 20


def _build_headers(token: Optional[str] = None) -> dict:
    headers = {"User-Agent": "AgentCodeReview"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _request(url: str, token: Optional[str], accept_json: bool = False, accept_diff: bool = False) -> bytes:
    """发起 HTTP 请求，token 无效时自动回退到无认证。"""
    headers = _build_headers(token)
    if accept_json:
        headers["Accept"] = "application/vnd.github+json"
    elif accept_diff:
        headers["Accept"] = "application/vnd.github.diff"
    request = Request(url, headers=headers)
    try:
        with urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            return response.read()
    except HTTPError as exc:
        if exc.code == 401 and token:
            # token 无效，回退到无认证重试
            headers.pop("Authorization", None)
            request = Request(url, headers=headers)
            with urlopen(request, timeout=REQUEST_TIMEOUT) as response:
                return response.read()
        raise


class RepositoryProvider:
    def __init__(self) -> None:
        settings = get_settings()
        self.token = settings.github_token
        self.mirror = settings.github_mirror
        self.last_repo: str = ""

    async def list_changes(self, repository: str, limit: int = 8) -> RepositoryChangesResponse:
        normalized = self._normalize_repository(repository)
        self.last_repo = normalized
        changes = await asyncio.to_thread(self._fetch_commits, normalized, limit)
        return RepositoryChangesResponse(repository=normalized, source="github", changes=changes)

    async def get_diff(self, repository: str, change_id: str) -> RepositoryDiffResponse:
        normalized = self._normalize_repository(repository)
        safe_sha = self._normalize_sha(change_id)
        diff = await asyncio.to_thread(self._fetch_commit_diff, normalized, safe_sha)
        return RepositoryDiffResponse(repository=normalized, change_id=safe_sha, source="github", diff=diff)

    def _api_url(self, path: str) -> str:
        base = self.mirror or GITHUB_API
        if self.mirror:
            return f"{self.mirror}{GITHUB_API}{path}"
        return f"{GITHUB_API}{path}"

    def _fetch_commits(self, repository: str, limit: int) -> List[RepositoryChange]:
        url = self._api_url(f"/repos/{repository}/commits?per_page={max(1, min(limit, 20))}")
        payload = json.loads(_request(url, self.token, accept_json=True).decode("utf-8"))
        changes = []
        for item in payload:
            commit = item.get("commit", {})
            author = commit.get("author", {}) or {}
            message = str(commit.get("message", "")).splitlines()[0]
            sha = item.get("sha", "")
            changes.append(
                RepositoryChange(
                    id=sha,
                    title=message or sha[:7],
                    author=author.get("name") or "unknown",
                    url=item.get("html_url") or f"{GITHUB_RAW}/{repository}/commit/{sha}",
                    created_at=author.get("date") or datetime.now(timezone.utc).isoformat(),
                    source="github",
                )
            )
        if not changes:
            raise ValueError("empty commit list")
        return changes

    def _fetch_commit_diff(self, repository: str, sha: str) -> str:
        # 使用 GitHub API + application/vnd.github.diff 获取 diff，比 raw github.com 更稳定
        url = self._api_url(f"/repos/{repository}/commits/{quote(sha, safe='')}")
        return _request(url, self.token, accept_json=False, accept_diff=True).decode("utf-8", errors="replace")

    def _normalize_repository(self, repository: str) -> str:
        normalized = repository.strip().removeprefix("https://github.com/").strip("/")
        parts = normalized.split("/")
        if len(parts) != 2 or not all(parts):
            raise ValueError("仓库格式必须为 owner/repo")
        return f"{parts[0]}/{parts[1]}"

    def _normalize_sha(self, sha: str) -> str:
        safe = sha.strip()
        if not safe or any(char in safe for char in "/\\?&# "):
            raise ValueError("invalid change id")
        return safe
