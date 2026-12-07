"""Case-scoped policy clause retrieval using SQLite FTS5/BM25 with a lexical fallback."""
from __future__ import annotations

import re
from dataclasses import dataclass
from math import exp
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .models import PolicyClause


@dataclass
class ClauseHit:
    clause: PolicyClause
    score: float
    method: str


def index_clause(db: Session, clause: PolicyClause) -> None:
    if db.bind is None or db.bind.dialect.name != "sqlite":
        return
    db.execute(text("DELETE FROM clause_fts WHERE clause_id = :id"), {"id": clause.id})
    db.execute(text("INSERT INTO clause_fts(clause_id, case_id, title, body) VALUES (:id, :case, :title, :body)"),
                {"id": clause.id, "case": clause.case_id, "title": clause.title, "body": clause.body})


def remove_document_index(db: Session, clause_ids: list[str]) -> None:
    if not clause_ids or db.bind is None or db.bind.dialect.name != "sqlite":
        return
    for clause_id in clause_ids:
        db.execute(text("DELETE FROM clause_fts WHERE clause_id = :id"), {"id": clause_id})


def search_clauses(db: Session, case_id: str, query: str, limit: int = 8) -> list[ClauseHit]:
    tokens = list(dict.fromkeys(re.findall(r"[\w]+", query.lower())))
    tokens = [t for t in tokens if len(t) > 2][:12]
    if not tokens:
        return []
    dialect = db.bind.dialect.name if db.bind is not None else ""
    if dialect == "sqlite":
        safe_query = " OR ".join(f'"{token.replace(chr(34), "")}"' for token in tokens)
        try:
            rows = db.execute(text("""SELECT clause_id, bm25(clause_fts, 3.0, 1.0) AS rank
                FROM clause_fts WHERE clause_fts MATCH :query AND case_id = :case_id
                ORDER BY rank LIMIT :limit"""),
                {"query": safe_query, "case_id": case_id, "limit": limit}).all()
            if rows:
                clauses = {c.id: c for c in db.query(PolicyClause).filter(PolicyClause.id.in_([r[0] for r in rows])).all()}
                hits = []
                for index, row in enumerate(rows):
                    clause = clauses.get(row[0])
                    if clause:
                        hits.append(ClauseHit(clause, round(max(0.25, 1.0 - index * 0.10), 3), "sqlite_fts5_bm25"))
                return hits
        except SQLAlchemyError:
            db.rollback()
    elif dialect == "postgresql":
        # PostgreSQL's built-in simple-language tsvector keeps retrieval operational
        # without requiring an external vector database or language-specific stemming.
        try:
            rows = db.execute(text("""SELECT id, ts_rank_cd(
                    to_tsvector('simple', coalesce(title, '') || ' ' || coalesce(body, '')),
                    plainto_tsquery('simple', :query)) AS rank
                FROM policy_clauses
                WHERE case_id = :case_id
                  AND to_tsvector('simple', coalesce(title, '') || ' ' || coalesce(body, ''))
                      @@ plainto_tsquery('simple', :query)
                ORDER BY rank DESC LIMIT :limit"""),
                {"query": " ".join(tokens), "case_id": case_id, "limit": limit}).all()
            if rows:
                clauses = {c.id: c for c in db.query(PolicyClause).filter(PolicyClause.id.in_([r[0] for r in rows])).all()}
                hits = []
                for row in rows:
                    clause = clauses.get(row[0])
                    if clause:
                        score = min(1.0, 1.0 - exp(-float(row[1] or 0) * 8.0))
                        hits.append(ClauseHit(clause, round(score, 3), "postgres_tsvector"))
                return hits
        except SQLAlchemyError:
            db.rollback()
    clauses = db.query(PolicyClause).filter(PolicyClause.case_id == case_id).all()
    scored: list[tuple[float, PolicyClause]] = []
    for clause in clauses:
        haystack = (clause.title + " " + clause.body + " " + clause.clause_type).lower()
        matched = sum(1 for token in tokens if token in haystack)
        if matched:
            score = matched / max(1, len(tokens))
            scored.append((score, clause))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [ClauseHit(clause, round(score, 3), "lexical_fallback") for score, clause in scored[:limit]]
