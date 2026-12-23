"""Print the environment variables for the staff login.

Usage:
  python -m talash.create_login <username>

Asks for the password twice without showing it. Nothing is saved: copy the output into .env
or the host's settings. Running it again changes the password and ends every open session.
"""

import argparse
import getpass
import secrets
import sys

from .auth import MIN_PASSWORD_LENGTH, hash_password


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Print the environment variables for the staff login.")
    parser.add_argument("username")
    username = parser.parse_args(argv).username.strip()
    if not username:
        parser.error("the username is empty")

    password = getpass.getpass("Password: ")
    if len(password) < MIN_PASSWORD_LENGTH:
        print(f"Use at least {MIN_PASSWORD_LENGTH} characters.", file=sys.stderr)
        return 1
    if password != getpass.getpass("Repeat it: "):
        print("The passwords do not match.", file=sys.stderr)
        return 1

    print(f"ADMIN_USERNAME={username}")
    print(f"ADMIN_PASSWORD_HASH={hash_password(password)}")
    print(f"AUTH_SECRET={secrets.token_urlsafe(48)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
