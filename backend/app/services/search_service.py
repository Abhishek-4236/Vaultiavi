from sqlalchemy import or_
from app.models.vault import Resource, Tag, Video


def resource_keyword_filter(term: str):
    term = term.strip()
    return or_(
        Resource.name.icontains(term, autoescape=True),
        Resource.description.icontains(term, autoescape=True),
        Resource.claim.icontains(term, autoescape=True),
        Resource.url.icontains(term, autoescape=True),
        Resource.category.icontains(term, autoescape=True),
        Resource.resource_type.icontains(term, autoescape=True),
        Resource.verification_status.icontains(term, autoescape=True),
        Video.title.icontains(term, autoescape=True),
        Resource.tags.any(Tag.name.icontains(term, autoescape=True)),
    )
