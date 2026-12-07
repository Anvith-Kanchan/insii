import pytest

from app.database import SessionLocal
from app.models import User
from app.provision import create_reviewer


def test_reviewer_can_only_be_provisioned_through_operator_helper():
    with SessionLocal() as db:
        user = create_reviewer(db, "New.Reviewer@example.test", "New Reviewer", "StrongReviewerPassword!123")
        assert user.email == "new.reviewer@example.test"
        assert user.role == "reviewer"
        assert db.query(User).filter(User.email == user.email).count() == 1


def test_provisioning_refuses_to_promote_an_existing_account():
    with SessionLocal() as db:
        holder = db.query(User).filter(User.email == "policyholder@insii.demo").one()
        assert holder.role == "policyholder"
        with pytest.raises(ValueError, match="already exists"):
            create_reviewer(db, holder.email, "Attacker", "StrongReviewerPassword!123")
        db.refresh(holder)
        assert holder.role == "policyholder"
