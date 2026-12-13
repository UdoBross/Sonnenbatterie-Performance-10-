# sonnenbatterie_local

Private Home Assistant custom integration for local sonnenBatterie API v2 access.

> **Status: early development / diagnostic scaffold.** Do not use for battery control.
> The first release is read-only. Exact endpoint and field mappings must be validated
> against the target battery/firmware before relying on energy values.

## Goals

- Local-only API communication (no sonnen cloud dependency).
- Single API client and coordinator to avoid duplicate polling.
- Sensor modules for energy flow, battery, cells, inverter and power meter.
- Preserve diagnostics and endpoint availability information.
- HACS-compatible repository structure.
- Safe read-only default; control platform is intentionally not implemented yet.

## Installation (manual during development)

Copy `custom_components/sonnenbatterie_local` into your Home Assistant
`/config/custom_components/` directory, restart Home Assistant, then add
**sonnenBatterie Local** under Settings → Devices & services.

Enter the battery's private LAN IP/hostname and API read token. Never publish
 the token or add it to Git.

## Important compatibility note

The API v2 resources and JSON keys can vary by device/firmware. This scaffold
probes a small set of candidate read endpoints and exposes only explicitly
mapped values. A successful connection does **not** yet prove that every sensor
is correctly mapped. First capture anonymized API payloads from the target
firmware and then finalize the schema. No write endpoints are called.

## Development

```bash
python -m pytest
```

## Repository privacy

This project is intended for a **private GitHub repository**. Do not change it
to public. Keep API tokens and battery IP-specific secrets out of commits.
