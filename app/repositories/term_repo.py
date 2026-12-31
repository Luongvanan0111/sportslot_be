from datetime import datetime

from sqlalchemy import ColumnElement, func, or_, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.term import Term, UserTermAcceptance
from app.utils.text import normalize_text

# Dedicated 64-bit PostgreSQL transaction advisory lock key for serializing terms writes.
_TERMS_WRITE_LOCK_KEY = 9042701


class TermRepository:
    """Data access layer for Terms of Service documents and user acceptances."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def acquire_write_lock(self) -> None:
        """Serialize write operations on terms within the current PostgreSQL transaction."""
        conn = await self.db.connection()
        if conn.dialect.name == "postgresql":
            await self.db.execute(
                text("SELECT pg_advisory_xact_lock(:lock_key)"),
                {"lock_key": _TERMS_WRITE_LOCK_KEY},
            )

    async def get_by_id(self, term_id: int) -> Term | None:
        """Fetch an active (non-deleted) term by ID."""
        stmt = select(Term).where(
            Term.id == term_id,
            Term.delete_flag.is_(False),
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_title_ci(
        self,
        title: str,
        *,
        exclude_id: int | None = None,
    ) -> Term | None:
        """Find a non-deleted term matching title ignoring case and extra whitespace."""
        clean_title = " ".join(title.split())
        if not clean_title:
            return None
        clean_lower = clean_title.lower()
        norm_key = normalize_text(clean_title)

        match_clauses = [func.lower(Term.title) == clean_lower]
        if norm_key:
            match_clauses.append(Term.title_no_uni == norm_key)

        stmt = select(Term).where(
            Term.delete_flag.is_(False),
            or_(*match_clauses),
        )
        if exclude_id is not None:
            stmt = stmt.where(Term.id != exclude_id)

        candidates = (await self.db.execute(stmt)).scalars().all()
        for candidate in candidates:
            if " ".join(candidate.title.split()).lower() == clean_lower:
                return candidate
        return None

    async def get_active_term(self) -> Term | None:
        """Return the currently active term (is_active = True)."""
        stmt = (
            select(Term)
            .where(
                Term.delete_flag.is_(False),
                Term.is_active.is_(True),
            )
            .order_by(Term.effective_at.desc(), Term.id.desc())
            .limit(1)
        )
        result = await self.db.execute(stmt)
        return result.scalar_one_or_none()

    async def clear_active_terms(
        self,
        *,
        updated_by: str | None = None,
        exclude_id: int | None = None,
    ) -> None:
        """Clear is_active on existing active non-deleted terms before activating another."""
        filters: list[ColumnElement[bool]] = [
            Term.delete_flag.is_(False),
            Term.is_active.is_(True),
        ]
        if exclude_id is not None:
            filters.append(Term.id != exclude_id)

        await self.db.execute(
            update(Term)
            .where(*filters)
            .values(is_active=False, updated_by=updated_by)
            .execution_options(synchronize_session="fetch")
        )
        await self.db.flush()

    async def count_acceptances(self, term_id: int) -> int:
        """Count total users who have accepted a given term."""
        stmt = select(func.count(UserTermAcceptance.user_id)).where(
            UserTermAcceptance.term_id == term_id
        )
        result = await self.db.execute(stmt)
        return int(result.scalar_one() or 0)

    async def list_terms_paginated(
        self,
        *,
        search: str | None = None,
        page: int = 1,
        size: int = 20,
    ) -> tuple[list[tuple[Term, int]], int]:
        """List non-deleted terms with acceptance counts, title search, and pagination."""
        accept_count_subq = (
            select(
                UserTermAcceptance.term_id.label("term_id"),
                func.count(UserTermAcceptance.user_id).label("acceptances_count"),
            )
            .group_by(UserTermAcceptance.term_id)
            .subquery()
        )

        filters: list[ColumnElement[bool]] = [Term.delete_flag.is_(False)]
        if search and search.strip():
            raw_pattern = f"%{search.strip()}%"
            norm_search = normalize_text(search)
            search_clauses = [Term.title.ilike(raw_pattern)]
            if norm_search:
                search_clauses.append(Term.title_no_uni.ilike(f"%{norm_search}%"))
            filters.append(or_(*search_clauses))

        count_stmt = select(func.count(Term.id)).where(*filters)
        total = int((await self.db.execute(count_stmt)).scalar_one() or 0)

        stmt = (
            select(
                Term,
                func.coalesce(accept_count_subq.c.acceptances_count, 0).label(
                    "acceptances_count"
                ),
            )
            .outerjoin(accept_count_subq, Term.id == accept_count_subq.c.term_id)
            .where(*filters)
            .order_by(
                Term.created_at.desc(),
                Term.id.desc(),
            )
            .offset((page - 1) * size)
            .limit(size)
        )
        rows = (await self.db.execute(stmt)).all()
        return [(row[0], int(row[1])) for row in rows], total

    async def create_term(
        self,
        *,
        title: str,
        title_no_uni: str,
        content: str,
        effective_at: datetime,
        is_active: bool = False,
        created_by: str | None = None,
    ) -> Term:
        """Insert a new term record."""
        term = Term(
            title=title,
            title_no_uni=title_no_uni,
            content=content,
            effective_at=effective_at,
            is_active=is_active,
            created_by=created_by,
            updated_by=created_by,
        )
        self.db.add(term)
        await self.db.flush()
        await self.db.refresh(term)
        return term

    async def update_term(
        self,
        term: Term,
        *,
        title: str | None = None,
        title_no_uni: str | None = None,
        content: str | None = None,
        effective_at: datetime | None = None,
        is_active: bool | None = None,
        updated_by: str | None = None,
    ) -> Term:
        """Update mutable fields on a term."""
        if title is not None:
            term.title = title
        if title_no_uni is not None:
            term.title_no_uni = title_no_uni
        if content is not None:
            term.content = content
        if effective_at is not None:
            term.effective_at = effective_at
        if is_active is not None:
            term.is_active = is_active
        term.updated_by = updated_by
        await self.db.flush()
        await self.db.refresh(term)
        return term

    async def soft_delete_term(
        self, term: Term, updated_by: str | None = None
    ) -> None:
        """Soft delete a term by setting delete_flag = True."""
        term.delete_flag = True
        term.updated_by = updated_by
        await self.db.flush()
