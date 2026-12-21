import logging
from uuid import UUID

import anyio
import certifi
import pytds
from OpenSSL import SSL

from api.gateway.domain.errors import IdentityUnavailable
from shared.database.sqlserver import parse_sqlserver

logger = logging.getLogger("simzy.gateway")
IDENTITY_TABLES = {
    "aspnet": ("dbo.AspNetUsers", "dbo.AspNetUserRoles", "dbo.AspNetRoles"),
    "app": ("dbo.AppUsers", "dbo.AppUserRoles", "dbo.AppRoles"),
}


class SqlTenantLookup:
    def __init__(self, connection_string: str, identity_tables: str = "aspnet"):
        if identity_tables not in IDENTITY_TABLES:
            raise ValueError("LXP_IDENTITY_TABLES must be aspnet or app")
        self.connection_string = connection_string
        self.identity_tables = identity_tables

    async def find_tenant(self, user_id: str) -> str | None:
        try:
            return await anyio.to_thread.run_sync(self._find_tenant, user_id)
        except (pytds.Error, OSError, TimeoutError, SSL.Error) as exc:
            logger.warning("LXP identity database is unavailable: %s", type(exc).__name__)
            raise IdentityUnavailable() from exc

    def _find_tenant(self, user_id: str) -> str | None:
        users, user_roles, roles = IDENTITY_TABLES[self.identity_tables]
        settings = parse_sqlserver(self.connection_string)
        connection = pytds.connect(
            server=settings["server"],
            port=settings["port"],
            database=settings["database"],
            user=settings["user"],
            password=settings["password"],
            cafile=certifi.where(),
            validate_host=True,
            readonly=True,
            login_timeout=10,
            timeout=10,
        )
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    f"""
                    SELECT u.TenantId
                    FROM {users} AS u
                    WHERE u.Id = %s AND u.IsActive = 1 AND u.IsDelete = 0 AND u.IsAnonymous = 0
                      AND (u.LockoutEnd IS NULL OR u.LockoutEnd <= SYSUTCDATETIME())
                      AND u.TenantId IS NOT NULL
                      AND EXISTS (
                          SELECT 1 FROM {user_roles} AS ur
                          JOIN {roles} AS r ON r.Id = ur.RoleId
                          WHERE ur.UserId = u.Id AND UPPER(r.Name) IN ('SUPER_ADMIN', 'ADMIN', 'MANAGER')
                      )
                    """,
                    (user_id,),
                )
                row = cursor.fetchone()
            if not row:
                return None
            tenant = UUID(str(row[0]))
            return str(tenant) if tenant.int else None
        finally:
            connection.close()
