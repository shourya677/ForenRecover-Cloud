from enum import StrEnum
from types import MappingProxyType


class Permission(StrEnum):

    DASHBOARD_READ = "dashboard:read"

    CASE_READ = "case:read"
    CASE_CREATE = "case:create"
    CASE_UPDATE = "case:update"

    EVIDENCE_READ = "evidence:read"
    EVIDENCE_ACQUIRE = "evidence:acquire"
    EVIDENCE_VERIFY = "evidence:verify"

    CUSTODY_READ = "custody:read"
    CUSTODY_VERIFY = "custody:verify"

    TIMELINE_READ = "timeline:read"
    TIMELINE_EXTRACT = "timeline:extract"

    CORRELATION_READ = "correlation:read"

    RECOVERY_READ = "recovery:read"

    REPORT_READ = "report:read"

    USER_MANAGE = "user:manage"

    AUDIT_READ = "audit:read"


READ_PERMISSIONS = frozenset({

    Permission.DASHBOARD_READ,

    Permission.CASE_READ,

    Permission.EVIDENCE_READ,

    Permission.CUSTODY_READ,
    Permission.CUSTODY_VERIFY,

    Permission.TIMELINE_READ,

    Permission.CORRELATION_READ,

    Permission.RECOVERY_READ,

    Permission.REPORT_READ,
})


INVESTIGATION_WRITE_PERMISSIONS = frozenset({

    Permission.CASE_CREATE,
    Permission.CASE_UPDATE,

    Permission.EVIDENCE_ACQUIRE,
    Permission.EVIDENCE_VERIFY,

    Permission.TIMELINE_EXTRACT,
})


ADMIN_PERMISSIONS = frozenset({

    Permission.USER_MANAGE,

    Permission.AUDIT_READ,
})


ROLE_PERMISSIONS = MappingProxyType({

    "VIEWER": READ_PERMISSIONS,

    "ANALYST": (
        READ_PERMISSIONS
        | INVESTIGATION_WRITE_PERMISSIONS
    ),

    "ADMIN": (
        READ_PERMISSIONS
        | INVESTIGATION_WRITE_PERMISSIONS
        | ADMIN_PERMISSIONS
    ),
})


def has_permission(
    role: str,
    permission: Permission,
) -> bool:

    if not isinstance(role, str):
        return False

    if not isinstance(permission, Permission):
        return False

    return permission in ROLE_PERMISSIONS.get(
        role,
        frozenset(),
    )


def permissions_for_role(
    role: str,
) -> tuple[str, ...]:

    if not isinstance(role, str):
        return ()

    permissions = ROLE_PERMISSIONS.get(
        role,
        frozenset(),
    )

    return tuple(
        sorted(
            permission.value
            for permission in permissions
        )
    )
