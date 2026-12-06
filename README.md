# Haystack Distributed Object Store

A distributed photo storage system inspired by Facebook's Haystack architecture, developed for the Net-Centric Computing course at Alexandria University.

## Overview

The system implements a custom append-only storage engine with in-memory metadata indexing, replicated storage, caching, crash recovery, and fault tolerance.

## Features

- Custom append-only volume files.
- In-memory indexing for efficient object retrieval.
- Photo replication across two independent storage nodes.
- Automatic conversion from PNG to WebP.
- Full-size and thumbnail image support.
- Separate Redis caches for metadata and photo bytes.
- Persistent metadata management using PostgreSQL.
- Logical deletion using tombstones.
- Storage compaction and space reclamation.
- Automatic index reconstruction after restart.
- Background synchronization of missed deletions.
- NGINX reverse proxy.
- Prometheus-compatible performance metrics.
- Docker Compose deployment.

## System Architecture

```mermaid
flowchart TD
    Client --> NGINX
    NGINX --> Frontend
    Frontend --> DC[Directory Cache]
    Frontend --> PC[Photo Cache]
    Frontend --> Directory
    Directory --> PostgreSQL
    Frontend --> S1[Photo Store 1]
    Frontend --> S2[Photo Store 2]
    S1 --> V1[(Volume File 1)]
    S2 --> V2[(Volume File 2)]
```

The system consists of eight independent containers communicating through a Docker bridge network.

## Technologies

| Technology | Purpose |
|---|---|
| Python 3.11 | Core implementation |
| FastAPI | HTTP services |
| Uvicorn | ASGI server |
| PostgreSQL | Persistent metadata |
| Redis | In-memory caching |
| Pillow | Image processing |
| NGINX | Reverse proxy |
| Prometheus Client | Monitoring and metrics |
| Docker Compose | Deployment |

## Getting Started

### Prerequisites

- Docker Desktop or Docker Engine
- Docker Compose

### Start the system

```bash
docker compose up -d --build --wait
```

### Check running services

```bash
docker compose ps
```

### Check system health

```bash
curl http://localhost:8080/healthz
```

### Stop the system

```bash
docker compose down
```

Persistent data is preserved in Docker named volumes.

## API Reference

| Method | Endpoint | Description |
|---|---|---|
| POST | `/photos` | Upload a PNG image |
| GET | `/photos/{id}?size=full` | Retrieve full-size image |
| GET | `/photos/{id}?size=thumb` | Retrieve thumbnail |
| DELETE | `/photos/{id}` | Delete a photo |
| GET | `/healthz` | Check system availability |
| GET | `/metrics` | Retrieve performance metrics |

### Upload Example

```bash
curl -X POST http://localhost:8080/photos \
  -H "Content-Type: image/png" \
  --data-binary "@test.png"
```

The API returns a unique photo identifier.

## Storage Design

Each storage node maintains a persistent append-only volume file and an in-memory index containing object identifiers, offsets, and sizes.

Record headers allow the index to be reconstructed after a restart without reading the complete image contents.

Deleted objects are marked using tombstone records. Compaction reclaims unused storage by copying active objects into a new volume file.

## Fault Tolerance

The system uses two replicated photo stores. Read requests fall back to another replica when a store becomes unavailable.

Redis failures are handled by retrieving data from the original storage or metadata service.

A background synchronization mechanism retries missed deletions to ensure that recovered replicas eventually remove deleted objects.

## Performance Results

The following results were obtained from local benchmarks using Docker Compose.

| Metric | Result |
|---|---:|
| Uploaded photos | 50 |
| Unique photo IDs | 50 |
| Concurrent client threads | 16 |
| Successful reads | 200/200 |
| Failed reads | 0 |
| P50 latency | 50.51 ms |
| P99 latency | 138.09 ms |
| Read throughput | 239.32 reads/sec |

### Cache Benchmark

| Metric | Cache Online | Cache Offline |
|---|---:|---:|
| Successful reads | 200 | 200 |
| Cache hits | 151 | 0 |
| Logical store reads | 49 | 200 |
| Cache hit rate | 75.5% | 0% |
| P50 latency | 75.83 ms | 7,947.82 ms |
| P99 latency | 168.13 ms | 23,490.11 ms |
| Throughput | 187.01 reads/sec | 1.60 reads/sec |

The photo cache reduced logical storage reads by 75.5% during the benchmark.

The offline-cache experiment includes connection failure and fallback overhead and should not be interpreted as a direct comparison of physical RAM and disk speeds.

## Resource Usage

- Eight independent containers.
- Combined configured container memory limits: 3,200 MiB.
- Observed memory usage: approximately 186 MiB.
- Reported Docker disk usage: approximately 1.51 GB.

## Running Benchmarks

Install the Python dependencies:

```bash
pip install -r requirements.txt
```

Supply a PNG image named `test.png` in the project root.

```bash
python tests/performance_test.py
python tests/cache_benchmark.py
```

The cache benchmark saves its results in `benchmark_results.json`.

## Known Limitations

- Uploads require successful replication on both storage nodes.
- PostgreSQL and the frontend remain single points of failure.
- Replica synchronization currently focuses on missed deletions.
- Compaction temporarily blocks operations on the affected storage node.
- Cache failure recovery introduces connection overhead.
- Store-read metrics count logical reads rather than physical disk operations.

## Reference

Beaver, D., Kumar, S., Li, H. C., Sobel, J., and Vajgel, P. (2010). *Finding a Needle in Haystack: Facebook's Photo Storage*. OSDI 2010.

## AI Assistance

ChatGPT was used to assist with implementation guidance, debugging, test development, documentation, and explanations of distributed storage concepts.

## Academic Context

Net-Centric Computing — Fall 2026  
Computer and Communications Engineering  
Faculty of Engineering, Alexandria University