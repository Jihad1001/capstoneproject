"""Discovery: run the search without blocking the event loop and normalise its output."""
import asyncio
import inspect
import logging
from typing import Any, Dict, List, Tuple

from starlette.concurrency import run_in_threadpool

from .. import config
from ..search.search_engine import search_information

log = logging.getLogger(__name__)

_LIST_KEYS = ("results", "items", "organic", "data", "hits", "documents")
_URL_KEYS = ("url", "link", "source_url", "href")
_TITLE_KEYS = ("title", "name", "headline")
_SNIPPET_KEYS = ("snippet", "content", "description", "body", "text", "summary")


class DiscoveryError(Exception):
    pass


def _first(d: Dict[str, Any], keys) -> str:
    for k in keys:
        v = d.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return ""


def normalize_results(payload: Any) -> List[Dict[str, str]]:
    """Turn whatever search_information returns into [{title, url, snippet}].

    Adjust the key lists above if your search engine uses other field names.
    """
    items: Any = payload
    if isinstance(payload, dict):
        items = next((payload[k] for k in _LIST_KEYS if isinstance(payload.get(k), list)), [])
    if not isinstance(items, list):
        return []
    out, seen = [], set()
    for it in items:
        if not isinstance(it, dict):
            continue
        url = _first(it, _URL_KEYS)
        if not url or url in seen:
            continue
        seen.add(url)
        out.append(
            {
                "title": _first(it, _TITLE_KEYS) or url,
                "url": url,
                "snippet": _first(it, _SNIPPET_KEYS)[:1000],
            }
        )
    return out[: config.MAX_SEARCH_RESULTS]


async def discover(query: str) -> Tuple[Dict[str, Any], List[Dict[str, str]]]:
    try:
        if inspect.iscoroutinefunction(search_information):
            call = search_information(query)
        else:
            call = run_in_threadpool(search_information, query)
        payload = await asyncio.wait_for(call, timeout=config.SEARCH_TIMEOUT_S)
    except asyncio.TimeoutError:
        raise DiscoveryError("The search took too long. Please try again.")
    except Exception:
        log.exception("search_information failed")
        raise DiscoveryError("The search service failed. Please try again.")
    raw = payload if isinstance(payload, dict) else {"results": payload}
    return raw, normalize_results(payload)
