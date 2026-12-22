# Free Mail Manager as a headless web app (see dockerapp.py). Build and run:
#   docker compose up -d        # then open http://localhost:8765/?t=<token> (docker compose logs -f freemail)
# Or without compose:
#   docker build -t freemail .
#   docker run -d -p 8765:8765 -e FREEMAIL_USER=prenom.nom@free.fr -e FREEMAIL_PASSWORD=... \
#     -v freemail-data:/data --name freemail freemail
FROM python:3.12-slim

LABEL org.opencontainers.image.source="https://github.com/jabassou/free-mail" \
      org.opencontainers.image.description="Free Mail Manager - headless web UI for a Free (Zimbra) mailbox"

WORKDIR /app
# Unbuffered stdout: print() is block-buffered (not line-buffered) once it isn't a TTY, which is always true
# under a container - without this, `docker logs`/`podman logs` show nothing until the process exits.
ENV PYTHONUNBUFFERED=1

COPY docker/requirements.txt docker/requirements.txt
RUN pip install --no-cache-dir -r docker/requirements.txt

COPY freemail.py mailweb.py webui.py extras.py macapp.py dockerapp.py VERSION \
     rules.example.yaml filters.example.yaml config.example.yaml ./
COPY web/ web/

# Trust any extra root CA dropped in docker/ca-certs/*.crt (not committed - see .gitignore). Needed when
# the Docker/Podman host's network does TLS inspection (a corporate proxy re-signing HTTPS with its own
# root): without the matching root in the trust store, the automatic webmail login fails with
# "SSLError ... self-signed certificate in certificate chain" even though the request itself is fine.
# requests/urllib3 use certifi's own bundle by default, not the system store, hence REQUESTS_CA_BUNDLE.
RUN command -v update-ca-certificates >/dev/null 2>&1 || \
    (apt-get update && apt-get install -y --no-install-recommends ca-certificates && rm -rf /var/lib/apt/lists/*)
COPY docker/ca-certs/ /usr/local/share/ca-certificates/extra/
RUN update-ca-certificates
ENV REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt \
    SSL_CERT_FILE=/etc/ssl/certs/ca-certificates.crt

# Code above is read-only; data (config, rules, filters, backups, reports, token) lives in /data, a
# separate volume - same split as the macOS/Windows apps' Application Support / %APPDATA% directory.
RUN useradd --create-home --uid 1000 freemail && mkdir -p /data && chown freemail:freemail /data
USER freemail
VOLUME ["/data"]
ENV FREEMAIL_DATA=/data

EXPOSE 8765
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
    CMD python -c "import os,urllib.request as u; u.urlopen('http://127.0.0.1:' + os.environ.get('FREEMAIL_PORT','8765') + '/', timeout=3)" || exit 1

ENTRYPOINT ["python", "dockerapp.py"]
