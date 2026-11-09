# Kakara VHP Patient Management System (icddr,b)

Front desk check-in, doctor consultation with Medex medicine autocomplete, printable icddr,b prescription,
records search, admin panel, and nightly encrypted backups to Convex. Built from the clickable mockup in
`mockup/` (the functional and visual spec).

- **Stack:** FastAPI + SQLite (WAL) via SQLAlchemy. The front end is the mockup's vanilla JS/CSS split into `static/`
  (`index.html`, `app.js`, `styles.css`, `i18n.js`, plus `admin.html` and `admin.js`). There is no build step.
- **Runs in Docker** (rootless Docker on the Contabo server). Compose project `kakara-pms`, container `kakara-pms-app`.
  Port range 3500–3599; the app listens on **3500**.
- **Roles:**
  - **assistant:** Front desk and Records.
  - **doctor:** Consultation and Records.
  - **admin:** the `/admin` page only, with no patient screens.
  - The API enforces these roles and returns 403 otherwise.

## Patients and phone numbers

Children can have a **Guardian** (for example "Mother: Rahima Begum"). It shows on the doctor's screen and next to
the name on the printed prescription. Family members can share one phone number (for example a mother who brings her daughter and son). Searching a
number lists everyone registered on it. The front desk picks the patient, or presses **+ New patient on this number**.
Each person gets their own patient ID and history. A patient with no phone can be registered from a name search
(**+ New patient without phone number**); a number can be added at a later visit. Registering the same name twice on one number is refused.
Databases created before this change are migrated automatically on start (the old one-patient-per-number rule is
removed; ids and visits are kept).

## Layout on the server

```
/opt/kakara-pms/
  .env                 secrets (mode 600) — see "Environment variables"
  ADMIN_PASSWORD.txt   first admin password (mode 600) — delete after changing it
  data/kakara.db       the database (+ -wal/-shm), data/medex/ (cached Medex zip)
  backups/             encrypted nightly backups, last 30 kept
  releases/<ts>/       one copy of the repo per deploy (last 5 kept)
  current -> releases/<ts>   live release; rollback = switch this link
  release.env          RELEASE/DATA_PATH/BACKUP_PATH of the live release
~/.config/systemd/user/kakara-pms.service, kakara-pms-backup.{service,timer}
```

## Setup / deploy

```bash
cp .env.example .env && chmod 600 .env       # then fill it in (see below); generate keys:
#   SECRET_KEY:  openssl rand -hex 32     BACKUP_KEY: openssl rand -base64 32     CONVEX_BACKUP_SECRET: openssl rand -hex 32
deploy/deploy.sh                              # build image, run API tests, start, health-check, switch "current"
```

`deploy/deploy.sh` never leaves the clinic without a working app. It runs the tests in the new image before anything
is started, and if the new release fails `GET /api/health` it restarts the previous release.
Rollback by hand: `deploy/rollback.sh` (previous release) or `deploy/rollback.sh /opt/kakara-pms/releases/<ts>`.

First start creates the user `admin` with a random password. The password is printed once in the container log and written
to `/opt/kakara-pms/ADMIN_PASSWORD.txt` (mode 600). Sign in at `/admin`, change it under "Your account", then delete the file.

Load or refresh the Medex drug list (BDDrugBank v1.0.0, about 24,700 brands, with dosage and indication text):

```bash
cd /opt/kakara-pms/current
docker compose --env-file ../.env --env-file ../release.env run --rm tools python -m scripts.load_medex
#   --zip PATH   use a downloaded zip      --fallback   use mockup/drugs.json (no dosage text)
```

Re-running is safe: existing drug ids are kept, so prescriptions stay linked to their drugs.

Import already-written prescriptions from JSON (idempotent; keeps their patient codes):
`docker compose … run --rm tools python -m scripts.import_visits /data/import/<file>.json`.

## Environment variables (`/opt/kakara-pms/.env`)

| Variable | Meaning |
|---|---|
| `COMPOSE_PROJECT_NAME` | `kakara-pms` |
| `SECRET_KEY` | signs the session cookie (≥32 chars). Changing it signs everyone out. |
| `BACKUP_KEY` | 32-byte base64 AES-256-GCM key for backups. **If you lose it, every backup is unreadable.** Keep a copy offline (password manager / sealed paper). |
| `CONVEX_URL` | Convex HTTP actions URL, e.g. `https://<deployment>.convex.site` |
| `CONVEX_BACKUP_SECRET` | shared secret sent as `X-Backup-Secret`; also set in Convex as `BACKUP_SECRET` |
| `CONVEX_DEPLOY_KEY` | used only to deploy `convex/` |
| `APP_PORT` | host port (3500) |
| `BIND_IP` | host interface: `0.0.0.0` = public, `100.66.166.29` = Tailscale only |
| `COOKIE_SECURE` | `1` once the site is served over HTTPS |
| `TRUST_PROXY` | `1` only when nginx in front sets `X-Real-IP` |

## Backups

The nightly backup is a systemd user timer that runs at 02:00 Asia/Dhaka. Each run does the following:
1. Takes a SQLite online-backup snapshot of the live database, then removes the Medex rows that were never
   prescribed (public reference data, ~99% of the file; prescribed medicines stay). A backup is tens of KB, not ~7 MB.
2. Compresses it with gzip and encrypts it with AES-256-GCM (format `KKB1 | nonce | ciphertext+tag`).
3. Writes it to `/opt/kakara-pms/backups` and keeps the last 30 files.
4. Uploads it to Convex file storage, which also records filename, size, sha256 and ts in the `backups` table.
   Convex also keeps only the newest 30 and deletes older ones.

Run a backup by hand with `systemctl --user start kakara-pms-backup.service`. To see the result, run
`journalctl --user -u kakara-pms-backup -n 20`.

The Convex project is in `convex/`. It has three HTTP routes:
- `POST /backup` stores a file.
- `GET /backups` lists stored files.
- `GET /backup?filename=` downloads one.

All three require the `X-Backup-Secret` header.

To deploy it:

```bash
cd convex && npm install
CONVEX_DEPLOY_KEY=… npx convex env set BACKUP_SECRET "$CONVEX_BACKUP_SECRET"
CONVEX_DEPLOY_KEY=… npx convex deploy      # production key; with a dev key use: npx convex dev --once
```

### Restore procedure

```bash
cd /opt/kakara-pms/current
C="docker compose --env-file ../.env --env-file ../release.env -f compose.yaml"
$C run --rm tools python -m scripts.restore_backup --list                       # what Convex holds
$C run --rm tools python -m scripts.restore_backup --latest --out /data/restored.db
#   or --name kakara-<ts>.db.gz.kkb   or   --file /backups/kakara-<ts>.db.gz.kkb (local copy, no network)
# the script verifies the checksum, decrypts, runs PRAGMA integrity_check and prints row counts. Then:
systemctl --user stop kakara-pms.service && $C stop app
mkdir -p /opt/kakara-pms/data/pre-restore && mv /opt/kakara-pms/data/kakara.db* /opt/kakara-pms/data/pre-restore/
mv /opt/kakara-pms/data/restored.db /opt/kakara-pms/data/kakara.db
systemctl --user start kakara-pms.service && curl -s http://127.0.0.1:3500/api/health
$C run --rm tools python -m scripts.load_medex      # backups hold only prescribed medicines: reload the full list
```

## Tests

- **API:** `docker build --target test -t kakara-pms:test . && docker run --rm --network none kakara-pms:test`
  runs pytest. It covers auth and roles, the rate limit, serial numbering across days, one visit per day,
  desk edits only while waiting, printed visits being read-only, status transitions, name lookup, drug-search
  ranking, the dose parser on 20 dosage texts, the clinic-history suggestion, e-signatures, and backup
  encrypt/decrypt with a live-WAL snapshot.
- **End-to-end (Playwright):** `tests/e2e/run.sh` starts a throwaway stack (`kakara-pms-e2e`, its own temporary
  database, no published ports) and drives both roles in English and in Bangla.

`deploy/deploy.sh` runs the API tests before every deploy.

## Going public with HTTPS (when the domain is ready)

1. Point the DNS A record at the server.
2. Install nginx and add `deploy/nginx-kakara-pms.conf`. Set `server_name`, listen on the public IP, and
   proxy to the app.
3. Run `certbot --nginx -d <domain>`.
4. Set `COOKIE_SECURE=1` and `TRUST_PROXY=1`, and bind the app to `127.0.0.1` (`BIND_IP`).
5. Redeploy.

## Notes

- Medex data is from BDDrugBank v1.0.0 (a medex.com.bd snapshot, Sept 2025), CC BY 4.0,
  https://zenodo.org/records/20749707.
- Dose suggestions are reference only. The source is the clinic's own history when a brand and strength
  has been prescribed at least 3 times, otherwise the adult part of the Medex dosage text. They never block the doctor.
