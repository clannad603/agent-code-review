from json import JSONDecodeError
from urllib.error import HTTPError, URLError

from fastapi import APIRouter, HTTPException, Query

from app.models import RepositoryChangesResponse, RepositoryDiffResponse
from app.repository_provider import RepositoryProvider

router = APIRouter(prefix="/api/repository", tags=["repository"])
provider = RepositoryProvider()


def _map_github_error(exc: Exception) -> HTTPException:
    if isinstance(exc, HTTPError):
        if exc.code == 401:
            detail = "GitHub API 认证失败，请检查 .env 中的 GITHUB_TOKEN 是否正确或重新生成。"
        elif exc.code == 403:
            detail = "GitHub API 频率超限（未配置 GITHUB_TOKEN 时限制为 60次/小时），请在 .env 中配置 GITHUB_TOKEN 或稍后再试。"
        elif exc.code == 404:
            detail = f"仓库 '{provider.last_repo}' 不存在或为私有仓库。"
        else:
            detail = f"GitHub API 返回错误 {exc.code}: {exc.reason}"
        return HTTPException(status_code=502, detail=detail)
    if isinstance(exc, URLError):
        return HTTPException(status_code=502, detail=f"无法连接 GitHub API，请检查网络。({exc.reason})")
    if isinstance(exc, (ValueError, JSONDecodeError)):
        return HTTPException(status_code=400, detail=str(exc))
    return HTTPException(status_code=500, detail=f"未知错误: {exc}")


@router.get("/changes", response_model=RepositoryChangesResponse)
async def list_repository_changes(
    repository: str = Query(..., min_length=3, description="GitHub repository, e.g. kweaver-ai/kweaver"),
    limit: int = Query(default=8, ge=1, le=20),
) -> RepositoryChangesResponse:
    try:
        return await provider.list_changes(repository, limit)
    except Exception as exc:
        raise _map_github_error(exc) from exc


@router.get("/diff", response_model=RepositoryDiffResponse)
async def get_repository_diff(
    repository: str = Query(..., min_length=3),
    change_id: str = Query(..., min_length=3),
) -> RepositoryDiffResponse:
    try:
        return await provider.get_diff(repository, change_id)
    except Exception as exc:
        raise _map_github_error(exc) from exc
