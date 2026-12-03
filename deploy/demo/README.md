# Running the demo reliably

Run from the repository root:

```powershell
docker compose -f docker-compose.yml -f docker-compose.demo.yml up -d
```

Use both files when starting or updating the demo. The override preserves the
public storage address and allows both the public site and local development
pages to access the API. Starting the backend with only the base file restores
the local-only storage settings.

The backend deliberately runs without automatic reload. Editing a Python file
does not restart the API or interrupt people using the app. After validating
backend changes in Docker, apply them explicitly:

```powershell
docker compose -f docker-compose.yml -f docker-compose.demo.yml restart backend
```

For Compose configuration changes, use `up -d` instead of `restart`.

Docker's backend health check uses `/ready`, which checks the database and Redis.
It does not test the laptop's internet connection or the public tunnel. A healthy
backend can still be unreachable over the public link during an internet outage.

During a demo, keep the laptop awake and the hotspot connected. Host sleep pauses
the local service as well as the tunnel. Check Windows **Settings > System >
Power & battery > Screen, sleep & hibernate timeouts** before presenting. Restore
your usual sleep settings afterward.

To inspect an interruption without exposing credentials:

```powershell
docker compose -f docker-compose.yml -f docker-compose.demo.yml ps
docker compose logs --since 10m --timestamps backend
docker compose -f docker-compose.yml -f docker-compose.demo.yml logs --since 10m --timestamps demo-proxy demo-tailscale
```

Record the approximate time and whether localhost also failed. A public-only
failure points to a different path than a failure affecting localhost too.
