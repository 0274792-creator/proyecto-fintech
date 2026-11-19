"""Create (or reset) a MarketLens trial profile on the Advanced plan.

Usage (from market_data_exports/):
    python create_trial_account.py                       # username "prueba.avanzado", random password
    python create_trial_account.py --username demo --password "mi-clave-segura"

The plan is activated as a simulated (no-charge) subscription. The password is
printed once and stored only as a PBKDF2 hash in the local SQLite database.
"""

from __future__ import annotations

import argparse
import secrets

import accounts
import billing


def create_trial(username: str, password: str, plan_id: str = "advanced") -> dict:
    accounts.initialize_accounts()
    try:
        user = accounts.create_account(username, password)
        created = True
    except accounts.AuthError:
        # Existing profile: reset its password so the printed credentials work.
        accounts._validate(username, password)
        with billing._connect() as connection:
            row = connection.execute("SELECT id, username, billing_id FROM users WHERE username = ?", (username,)).fetchone()
            if row is None:
                raise
            connection.execute("UPDATE users SET password_hash = ? WHERE id = ?", (accounts.hash_password(password), row["id"]))
            connection.execute("DELETE FROM sessions WHERE user_id = ?", (row["id"],))
        user = {"id": row["id"], "username": row["username"], "billing_id": row["billing_id"]}
        created = False
    status = billing.activate_simulated_plan(user["billing_id"], plan_id)
    return {"created": created, "username": user["username"], "plan": status["plan_name"],
            "downloads_limit": status["downloads_limit"], "analytics": status["analytics_enabled"]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--username", default="prueba.avanzado")
    parser.add_argument("--password", default=None, help="Defaults to a random password printed once.")
    parser.add_argument("--plan", default="advanced", choices=sorted(billing.PLANS))
    args = parser.parse_args()
    password = args.password or secrets.token_urlsafe(9)
    result = create_trial(args.username, password, args.plan)
    print(f"{'Created' if result['created'] else 'Reset'} trial profile on plan {result['plan']}")
    print(f"  username: {result['username']}")
    print(f"  password: {password}")
    limit = "unlimited" if result["downloads_limit"] is None else result["downloads_limit"]
    print(f"  CSV exports/month: {limit} · full analytics: {result['analytics']}")
    print(f"  database: {billing.DB_PATH}")


if __name__ == "__main__":
    main()
