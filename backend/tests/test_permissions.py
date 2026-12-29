import pytest

from backend.app.core.permissions import (
    Permission,
    ROLE_PERMISSIONS,
    has_permission,
    permissions_for_role,
)

from backend.app.core.rbac import (
    require_permission,
)


EXPECTED = {

    "VIEWER": {
        "dashboard:read",
        "case:read",
        "evidence:read",
        "custody:read",
        "custody:verify",
        "timeline:read",
        "correlation:read",
        "recovery:read",
        "report:read",
    },

    "ANALYST": {
        "dashboard:read",
        "case:read",
        "case:create",
        "case:update",
        "evidence:read",
        "evidence:acquire",
        "evidence:verify",
        "custody:read",
        "custody:verify",
        "timeline:read",
        "timeline:extract",
        "correlation:read",
        "recovery:read",
        "report:read",
    },

    "ADMIN": {
        "dashboard:read",
        "case:read",
        "case:create",
        "case:update",
        "evidence:read",
        "evidence:acquire",
        "evidence:verify",
        "custody:read",
        "custody:verify",
        "timeline:read",
        "timeline:extract",
        "correlation:read",
        "recovery:read",
        "report:read",
        "user:manage",
        "audit:read",
    },
}


@pytest.mark.parametrize(
    "role",
    ["ADMIN", "ANALYST", "VIEWER"],
)
@pytest.mark.parametrize(
    "permission",
    list(Permission),
)
def test_permission_matrix(role, permission):

    expected = (
        permission.value in EXPECTED[role]
    )

    assert has_permission(
        role,
        permission,
    ) is expected


@pytest.mark.parametrize(
    "role",
    ["ADMIN", "ANALYST", "VIEWER"],
)
def test_permission_inventory(role):

    assert set(
        permissions_for_role(role)
    ) == EXPECTED[role]


@pytest.mark.parametrize(
    "role",
    [
        "ROOT",
        "SUPERUSER",
        "admin",
        "",
        None,
    ],
)
def test_unknown_role_denied(role):

    for permission in Permission:

        assert not has_permission(
            role,
            permission,
        )


def test_unknown_role_inventory():

    assert permissions_for_role("ROOT") == ()


def test_invalid_permission_denied():

    assert not has_permission(
        "ADMIN",
        "unknown:permission",
    )


def test_raw_permission_string_denied():

    assert not has_permission(
        "ADMIN",
        "case:read",
    )


def test_role_mapping_immutable():

    with pytest.raises(TypeError):

        ROLE_PERMISSIONS["VIEWER"] = frozenset(
            Permission
        )


def test_permission_sets_immutable():

    assert isinstance(
        ROLE_PERMISSIONS["VIEWER"],
        frozenset,
    )


def test_role_hierarchy():

    assert (
        ROLE_PERMISSIONS["VIEWER"]
        < ROLE_PERMISSIONS["ANALYST"]
        < ROLE_PERMISSIONS["ADMIN"]
    )


def test_all_permissions_assigned():

    assert ROLE_PERMISSIONS["ADMIN"] == frozenset(
        Permission
    )


def test_permission_count():

    assert len(Permission) == 16


def test_invalid_dependency_configuration():

    with pytest.raises(ValueError):

        require_permission("invalid")


def test_valid_dependency_configuration():

    dependency = require_permission(
        Permission.CASE_READ
    )

    assert callable(dependency)


def test_evidence_verification_is_restricted():

    assert not has_permission(
        "VIEWER",
        Permission.EVIDENCE_VERIFY,
    )


def test_custody_verification_is_read_only():

    assert has_permission(
        "VIEWER",
        Permission.CUSTODY_VERIFY,
    )
