import getpass
import sys
import warnings

from backend.app.core.config import DATABASE_PATH
from backend.app.core.database import Database

from backend.app.core.auth_crypto import (
    normalize_username,
    validate_password,
)

from backend.app.services.admin_service import (
    AdminService,
    ProvisioningError,
)


def main() -> int:

    print("========================================")
    print(" FORENRECOVER ADMINISTRATOR PROVISIONING")
    print("========================================")

    if len(sys.argv) != 1:

        print("Command-line credentials are not accepted.")

        return 1

    if not sys.stdin.isatty():

        print("An interactive terminal is required.")

        return 1

    if not DATABASE_PATH.is_file():

        print("Existing application database not found.")

        return 1

    database = Database(DATABASE_PATH)

    try:

        with database.read() as conn:

            count = conn.execute(
                "SELECT COUNT(*) FROM auth_users"
            ).fetchone()[0]

        if count != 0:

            print(
                "Provisioning refused: "
                "user accounts already exist."
            )

            return 1

        username = normalize_username(
            input("Administrator username: ")
        )

        with warnings.catch_warnings():

            warnings.simplefilter(
                "error",
                getpass.GetPassWarning,
            )

            password = getpass.getpass(
                "Administrator password: "
            )

            confirmation = getpass.getpass(
                "Confirm administrator password: "
            )

        if password != confirmation:

            print("Passwords do not match.")

            return 1

        validate_password(password)

        print("\nAccount:", username)
        print("Role: ADMIN")

        approval = input(
            "Type PROVISION to continue: "
        )

        if approval != "PROVISION":

            print("Provisioning cancelled.")

            return 1

        service = AdminService(database)

        user = service.provision_initial_admin(
            username,
            password,
        )

        print("\n[PASS] Administrator created")
        print("[PASS] Password stored as Argon2id hash")
        print("[PASS] Account creation audited")
        print("Username:", user["username"])
        print("Role:", user["role"])
        print("Account ID:", user["id"])

        return 0

    except (KeyboardInterrupt, EOFError):

        print("\nProvisioning cancelled.")

        return 1

    except getpass.GetPassWarning:

        print("Secure password entry unavailable.")

        return 1

    except (ValueError, ProvisioningError) as error:

        print(str(error))

        return 1

    except Exception:

        print(
            "Provisioning failed. "
            "No credentials will be displayed."
        )

        return 1


if __name__ == "__main__":

    raise SystemExit(main())
