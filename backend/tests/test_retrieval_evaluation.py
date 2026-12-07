"""Small repeatable retrieval smoke set; expected concepts are synthetic fixture clauses."""
from app.database import SessionLocal
from app.models import PolicyClause
from app.retrieval import search_clauses
from conftest import get_case_id, sign_in


EVALUATION = [
    ("room rent limit", "room rent and boarding limit"),
    ("co payment percentage admissible claim", "Co-payment"),
    ("personal comfort toiletries excluded non payable list", "Non-medical exclusions"),
    ("pre existing disease waiting period portability diagnosis", "Waiting periods"),
    ("pre hospitalisation post hospitalisation days", "Pre and post hospitalisation"),
]


def test_retrieval_evaluation_expected_concepts_are_found(client):
    sign_in(client)
    case_id = get_case_id(client)
    with SessionLocal() as db:
        failures = []
        methods = set()
        for query, expected_title in EVALUATION:
            hits = search_clauses(db, case_id, query, limit=5)
            methods.update(hit.method for hit in hits)
            titles = [hit.clause.title.lower() for hit in hits]
            bodies = [hit.clause.body.lower() for hit in hits]
            if not any(expected_title.lower() in title or expected_title.lower() in body for title, body in zip(titles, bodies)):
                failures.append((query, expected_title, titles))
        assert not failures, failures
        assert methods & {"sqlite_fts5_bm25", "lexical_fallback"}
