# Pilot deployment on an India-hosted server

The Render demo uses made-up records only. A pilot with real families runs on a server in India that the project (or the department) controls. This runbook has not been tried on a real VM yet.

## 1. Server

- One small Linux VM in an India region (2 vCPU, 4 GB RAM is plenty for one taluk). Ubuntu LTS.
- A domain name pointed at it (needed for HTTPS and for the WhatsApp webhook).
- Open ports 80 and 443 only. SSH by key, password login off.

```bash
sudo apt-get update && sudo apt-get install -y docker.io caddy
sudo usermod -aG docker $USER   # log out and in again
```

## 2. Secrets

Create `/srv/pauti/env` (readable by root only, `chmod 600`). Never commit it.

```
PAUTI_ADAPTERS=public
PAUTI_JOBS=1
PAUTI_SECRET=<long random string>
PAUTI_FERNET_KEY=<python3 -c "from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())">
SURVEY_DB=/data/karnataka_lands_full.db
SARVAM_API_KEY=...
WA_TOKEN=...
WA_PHONE_ID=...
WA_APP_SECRET=...
WA_VERIFY=...
```

Keep a copy of `PAUTI_FERNET_KEY` somewhere safe and offline. Without it, backups and stored phone numbers cannot be read.

## 3. Run

```bash
git clone https://github.com/Pranav-error/pauti-mitra && cd pauti-mitra
docker build -t pauti .
sudo mkdir -p /srv/pauti/data && sudo chown 1000 /srv/pauti/data      # the image runs as a non-root user
sudo cp karnataka_lands_full.db /srv/pauti/data/                         # survey index, not in the repo
docker run -d --name pauti --restart unless-stopped --env-file /srv/pauti/env \
  -v /srv/pauti/data:/data -p 127.0.0.1:8000:8000 pauti
docker exec pauti python -m server.admin add-user --name "<officer>" --phone <phone> --role officer \
  --password <temporary> --village <village code>
```

Check the user id the image runs as (`docker run --rm pauti id -u`) if the `chown` above does not match.

`/etc/caddy/Caddyfile` (Caddy gets and renews the HTTPS certificate itself):

```
pauti.example.in {
    reverse_proxy 127.0.0.1:8000
}
```

`sudo systemctl reload caddy`, then open `https://pauti.example.in/healthz`. It should answer `{"ok":true}`.

## 4. Backups

Nightly encrypted backup, kept for 14 days. Copy them off the server too (another region or an offline disk).

```cron
30 2 * * * docker exec pauti python -m server.admin backup /data/backup-$(date +\%F).enc && find /srv/pauti/data -name 'backup-*.enc' -mtime +14 -delete
```

## 5. Restore

```bash
docker stop pauti
# restore refuses to overwrite: restore to a new file, then swap it in
docker run --rm --env-file /srv/pauti/env -e DATABASE_URL=sqlite:////data/restored.db -v /srv/pauti/data:/data \
  pauti python -m server.admin restore /data/backup-YYYY-MM-DD.enc
mv /srv/pauti/data/pauti.db /srv/pauti/data/pauti.db.old && mv /srv/pauti/data/restored.db /srv/pauti/data/pauti.db
docker start pauti
```

Practise a restore once before the pilot starts.

## 6. Updates

```bash
git pull && docker build -t pauti . && docker stop pauti && docker rm pauti && <the docker run line above>
```

The database lives in `/srv/pauti/data`, so it survives the update. Take a backup first.

## 7. Later

- More than one taluk, or several servers: switch `DATABASE_URL` to PostgreSQL. Back it up with `pg_dump`; `server.admin backup` covers SQLite only.
- Hosting with the State Data Centre and official data feeds need agreements with the Revenue Department: see the architecture design doc, phase 5.
