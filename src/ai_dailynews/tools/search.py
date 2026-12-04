import re
import time
import trafilatura
from agents import function_tool
from ddgs import DDGS
from ai_dailynews.config import MAX_SOURCES, MIN_CHARS, MAX_CHARS


CITATION_MARKERS = re.compile(r"\[(?:\d+|[a-z]|citation needed)\]")


def clean_text(text):
    text = CITATION_MARKERS.sub("", text)
    paragraphs = [line.strip() for line in text.splitlines() if line.strip()]
    return "\n\n".join(paragraphs)


def truncate(text, max_chars=MAX_CHARS):
    if len(text) <= max_chars:
        return text
    cut = text[:max_chars]
    boundary = cut.rfind("\n\n")
    if boundary < max_chars // 2:
        boundary = cut.rfind(". ") + 1
    return cut[:boundary].rstrip() + "\n\n[...]"


def format_source(index, url, doc):
    header = [f"Titre : {doc.title}" if doc.title else None,
              f"Site : {doc.sitename}" if doc.sitename else None,
              f"Date : {doc.date}" if doc.date else None,
              f"URL : {url}"]
    header = "\n".join(line for line in header if line)
    return f'<source index="{index}">\n{header}\n\n{truncate(clean_text(doc.text))}\n</source>'


@function_tool
def search_tool(query: str) -> str:
    """
    Search the web and return the text of the first 2 readable pages, each in a
    <source> block with its title, site, date and URL.

    Args:
        query: The search query, 4 to 10 words, without search operators or quotation marks.

    Returns:
        The extracted pages, each in a <source> block, or a message saying that nothing
        could be extracted or that the search failed.
    """
    try:
        with DDGS() as ddgs:
            results = ddgs.text(query, max_results=10)
    except Exception as e:
        return f"Erreur lors de la recherche web : {e}"

    sources = []
    for r in results:
        url = r.get("url") or r.get("href")
        if not url:
            continue
        downloaded = trafilatura.fetch_url(url)
        if not downloaded:
            continue
        doc = trafilatura.bare_extraction(
            downloaded,
            url=url,
            with_metadata=True,
            include_comments=False,
            include_tables=False,
            favor_precision=True,
        )
        if doc and doc.text and len(doc.text) > MIN_CHARS:
            sources.append(format_source(len(sources) + 1, url, doc))
        if len(sources) == MAX_SOURCES:
            break
        time.sleep(1)

    if not sources:
        return f"Aucune information additionnelle n'a pu être extraite pour la requête : {query}"
    return f"Résultats pour la requête : {query}\n\n" + "\n\n".join(sources)
