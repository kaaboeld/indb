# Self-host

This page is the packed release named **latest**. It is not a build from this git tree, and it is not the Fly app.

`latest` is whatever cut was packed last. Right now that cut is **0.11.5**. The next pack replaces this name and leaves the numbered file where it is.

The GitHub Release for this cut is source zip `indb-latest.zip` (INDB 0.11.5). A `docker save` of `indb:0.11.5` is a separate, much larger artifact.

| | |
|---|---|
| Latest (source zip) | https://github.com/kaaboeld/indb/releases/download/v0.11.5/indb-latest.zip |
| Checksum | https://github.com/kaaboeld/indb/releases/download/v0.11.5/SHA256SUMS |
| This cut, pinned | https://github.com/kaaboeld/indb/releases/tag/v0.11.5 |
| Image tag (if you build) | `indb:latest` (`indb:0.11.5`) |
| Same cut, public | https://api.indb.tech/health |

The previous packed file, 0.8.0, stays at its own URL. Do not mix the two volumes.

## Load and run

```bash
curl -fsSL -o indb-latest.zip https://github.com/kaaboeld/indb/releases/download/v0.11.5/indb-latest.zip
curl -fsSL -o SHA256SUMS https://github.com/kaaboeld/indb/releases/download/v0.11.5/SHA256SUMS
shasum -a 256 -c SHA256SUMS

unzip -q indb-latest.zip
cd indb-main
docker compose -f docker-compose.standalone.yml up --build -d
```

```bash
curl http://127.0.0.1:8000/health
# {"status":"ok","version":"0.11.5"}
```

A write sends the same secret in `X-API-Key`. Without that header a write is rejected. Reads stay open. `API_KEYS` is `secret:role:name`. The role is `writer` or `admin`.

```bash
curl -X POST http://127.0.0.1:8000/api/v2/events \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: your-secret' \
  -d '{"raw_data_anchor":["first","fact"],"location":"here"}'
```

| | |
|---|---|
| HTTP, WUI, OpenAPI | http://127.0.0.1:8000 · `/wui/` · `/docs` |
| TUI | `docker run --rm -it --network container:indb indb:latest tui` |
| UDP | `9001` |
| gRPC | `50051` |
| Data | Docker volume `indb-data`, mounted at `/data` |

The volume holds `indb.bin`, the key, and `cold.bin`. Removing the container does not remove that volume. A new `docker run` against the same volume continues the same memory.

## What is not in the file

The landing site, the MkDocs book, and this git tree are not in the image. Building `docker compose` from the repository is a different act: that compiles whatever is checked out. This zip is the latest GitHub Release source cut. Legacy `docker save` archives (for example 0.8.0) stay at https://indb.tech/releases/.

Raft is off. One process is the database.
