"""Recherche plein texte des références institutionnelles actives dans PostgreSQL."""
import re

from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector

from reports.models import KnowledgeEntry


def search_knowledge_entries(query_text, limit=3):
    terms = re.findall(r"[^\W_]+", query_text or "", flags=re.UNICODE)
    if not terms:
        return []

    query = SearchQuery(terms[0], config="french")
    for term in terms[1:12]:
        query |= SearchQuery(term, config="french")

    vector = (
        SearchVector("title", weight="A", config="french")
        + SearchVector("content", weight="B", config="french")
        + SearchVector("territory", weight="C", config="french")
    )
    return list(
        KnowledgeEntry.objects.filter(is_active=True)
        .annotate(rank=SearchRank(vector, query))
        .filter(rank__gt=0)
        .order_by("-rank", "title")[:limit]
    )
