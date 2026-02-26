import asyncio
from duckduckgo_search import DDGS
import trafilatura

def _sync_search(query: str, num_results: int) -> list[dict]:
    results = []
    with DDGS() as ddgs:
        for r in ddgs.text(query, max_results=num_results):
            results.append(r)
    return results

async def search_duckduckgo(query: str, num_results: int = 3) -> list[dict]:
    """Asynchronously search DuckDuckGo."""
    try:
        loop = asyncio.get_event_loop()
        results = await loop.run_in_executor(None, _sync_search, query, num_results)
        return results
    except Exception as e:
        print(f"Error searching for {query}: {e}")
        return []

async def scrape_url(url: str) -> str:
    """Asynchronously scrape a URL using Trafilatura in an executor."""
    try:
        loop = asyncio.get_event_loop()
        # trafilatura fetch_url is blocking, so run in executor
        downloaded = await loop.run_in_executor(None, trafilatura.fetch_url, url)
        if downloaded:
            text = await loop.run_in_executor(None, trafilatura.extract, downloaded)
            return text if text else ""
        return ""
    except Exception as e:
        print(f"Error scraping {url}: {e}")
        return ""
