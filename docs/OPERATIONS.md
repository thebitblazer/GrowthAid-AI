# Operations, privacy and deployment

## Local startup

Use [the isolated launcher](../README.md) for presentations. For offline Windows installation, use a matching connected Windows x64 Python 3.12 machine to prepare the wheel folder.

~~~powershell
py -3.12 -m pip download --only-binary=:all: --require-hashes -r windows.lock -d wheels
~~~

Transfer wheels alongside the source. Run `.\setup.bat` only with the intended GROWTH_HOME selected. Setup installs the locked dependencies and runs storage.py init. With an empty store in **local** mode this creates an older teaching clinic with a shared generated password for doctor, nurse, admin and family. Never reuse it for real records. Prefer demo.bat for separate credentials. Local start.bat uses the default private folder and port 5055 unless overridden.

The isolated demo uses private/demo and port 5070. On non-Windows systems use Python 3.12, a virtual environment and requirements.txt. Run demo.py once, then set GROWTH_MODE=demo, GROWTH_HOME to the absolute private/demo directory and GROWTH_PORT=5070 before starting app.py. Keep deployment and demo environments separate.

## Backup, migration and recovery

Stop writes before upgrading. Save the entire original store and source separately **before** running new code. Startup and storage.py commands initialize the schema. Existing v1 tables are retained, new tables and indexes added, and user_version set to 2. Newer versions are rejected. Use a disposable copy for a rehearsal. Never run an older release against a migrated store.

For routine backups set the intended environment. Use an existing restricted destination directory and a new file name.

~~~powershell
$py = ".\.venv\Scripts\python.exe"
& $py storage.py backup "D:\SecureBackups\clinic-01.db"
Get-FileHash "D:\SecureBackups\clinic-01.db" -Algorithm SHA256
~~~

This uses the SQLite backup API and checks integrity and foreign keys. Store checksums separately. Protect keys, configurations, research inputs and exports separately from database backups. Encrypt, restrict access and test recovery periodically. To restore, stop the service, preserve the current store, verify the expected hash and copy into a **new** folder. For example, in a fresh local shell with no secret override:

~~~powershell
$env:GROWTH_HOME = "D:\GrowthAid-Restore-01"
New-Item -ItemType Directory -Path $env:GROWTH_HOME -ErrorAction Stop
Copy-Item "D:\SecureBackups\clinic-01.db" "$env:GROWTH_HOME\clinic.db" -ErrorAction Stop
& $py -c "import os,sqlite3,pathlib; p=pathlib.Path(os.environ['GROWTH_HOME'])/'clinic.db'; db=sqlite3.connect(p.as_uri()+'?mode=ro',uri=True); assert db.execute('pragma integrity_check').fetchall()==[('ok',)] and not db.execute('pragma foreign_key_check').fetchall()"
~~~

Stop on any error. Confirm counts, accounts and audit history before restarting. Use a fresh signing secret. Keep optional push disabled until subscriptions have been checked. An operator purge cascades child records and requires explicit confirmation. Audit identifiers, exports and prior backups can remain. Define retention and disposal independently.

## Controlled deployment rehearsal

Only proceed in a protected staging environment with fictional data. Set process variables through a service manager using [the template](../.env.example). There is no dotenv loader. Set GROWTH_MODE=production, GROWTH_HOME to a dedicated absolute persistent directory outside the checkout, GROWTH_HOST to the exact DNS name, GROWTH_HTTPS=1 and GROWTH_SECRET to an independently generated random value of at least 48 characters. Generate with Python secrets.token_urlsafe(64) inside a secret manager. Never log or commit the value. A wrong mode can start a local instance. Verify deployment configuration explicitly.

~~~powershell
$py = ".\.venv\Scripts\python.exe"
& $py storage.py init
& $py storage.py user clinician01 doctor
& $py storage.py user nurse01 nurse
& $py storage.py user analyst01 admin
& $py app.py
~~~

Production init seeds no users. Enter passwords at the hidden prompt. Use storage.py reset LOGIN for operator resets and deliver caregiver invitations in person. Supervise one Waitress service with automatic restart as a dedicated unprivileged user. It binds only to 127.0.0.1. Keep the host single-tenant. The proxy on that machine must replace forwarded protocol and Host headers. Reject unrecognized hostnames at the edge. Example inside an HTTPS nginx server with certificates and an exact server_name:

~~~nginx
location / {
    client_max_body_size 32k;
    proxy_pass http://127.0.0.1:5055;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto https;
    proxy_cache off;
    access_log off;
}
~~~

Enforce modern TLS, redirect HTTP at the proxy, rate-limit login and activation by source, and limit access to the approved network. GET /healthz should return 200 with status ok through HTTPS. It checks schema connectivity only. No deployment was performed. SQLite fits single-host demonstrations. Keep files off network shares. Before concurrent multi-site use, engineer and test a PostgreSQL migration with row-level authorization, transaction and backup reviews. Changing a connection string is insufficient.

## Notifications and browser installation

The process checks reminders hourly, on sign-in and when opening the inbox. Run notifications.py under the same configuration for an independent scheduled pass. Unique event keys suppress repeats. Monthly notices count 30-day periods since last measurement or registration until age five. Upcoming plans cover seven days and transition to overdue. Staff and families can manage preferences. Clinical flags remain visible independently of inbox choices.

Install via the browser menu where supported over HTTPS or localhost. Five public assets are cached. Patient pages, PDFs, sign-in and API responses require network access. Revoke browser permissions and remove local downloads when retiring a device.

Opt-in browser alerts use an open page and polling. For optional background Web Push, review provider terms, install requirements-push.txt separately, configure GROWTH_VAPID_PUBLIC, GROWTH_VAPID_PRIVATE and GROWTH_VAPID_CONTACT, then schedule push.py in production after approval. Only generic alerts are sent. Subscription endpoints and keys are sensitive. Delivery depends on browser permission, supported providers and connectivity. No email or SMS service is connected. Never rely on reminders for emergencies.

## Security review

- Werkzeug password hashes, signed HttpOnly SameSite Strict sessions, Secure cookies and HSTS in production, host validation, 25-minute session expiry and account epoch revocation. Failed login limits are six per login or thirty overall in five minutes. A global limit can affect unrelated users.
- CSRF validation, duplicate-form-key rejection, input constraints, parameterized database values, Jinja escaping, restrictive CSP, frame denial, no-referrer and no-store responses. Clinical record authorization is enforced by the server. Invitation secrets are random, stored hashed, single-use and expire in 24 hours.
- Staff have clinic-wide access. No MFA, hardware identity proof, immutable audit store, built-in disk encryption or tenant partitioning. Protect SQLite, operator access, backups, browser profiles, downloaded reports and logs. Use unique identities, encrypted volumes and least-privilege ACLs. Avoid shared devices.
- Check dependencies before each deployment. The Windows runtime review flagged [a Pillow advisory](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9). No user image upload or ImageMath workflow is exposed. Review patched versions and regenerate the lock and wheel cache together. pip check verifies dependency compatibility only.
- Require independent privacy, threat-model, data licensing, accessibility and clinical safety reviews before supervised evaluation involving real data. No compliance certification is implied.
