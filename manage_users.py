"""Command-line user management (handy if you forget the admin password).

  python manage_users.py list
  python manage_users.py create <username> "<Full Name>" <email> [--admin]
  python manage_users.py reset <username>
"""
import getpass
import sys

from featuresense import auth


def find(username):
    for u in auth.list_users():
        if u["username"].lower() == username.lower():
            return u
    sys.exit(f"No such user: {username}")


def main(argv):
    auth.init_db()
    if len(argv) >= 2 and argv[1] == "list":
        for u in auth.list_users():
            print(f"#{u['id']:<3} {u['username']:<20} {u['role']:<8} {'active' if u['is_active'] else 'disabled':<9} {u['email']}")
    elif len(argv) >= 3 and argv[1] == "reset":
        u = find(argv[2])
        ok, msg = auth.set_password(u["id"], getpass.getpass("New password: "))
        print(msg)
    elif len(argv) >= 5 and argv[1] == "create":
        pw = getpass.getpass("Password: ")
        ok, msg = auth.register(argv[3], argv[2], argv[4], pw, pw)
        print(msg)
        if ok and "--admin" in argv:
            u = find(argv[2])
            import sqlite3
            with auth._conn() as c:
                c.execute("UPDATE users SET role='admin' WHERE id=?", (u["id"],))
            print("Role set to admin.")
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv)
