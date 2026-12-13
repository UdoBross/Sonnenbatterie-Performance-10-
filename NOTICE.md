# Third-party acknowledgements

This integration is an independent read-only implementation informed by API
coverage documented by the following projects:

- [mrpointblue/sonnenBatterie-Integration](https://github.com/mrpointblue/sonnenBatterie-Integration)
  — MIT License, copyright 2025 sonnenbatterie HA Integration.
  Reference for eco 8/9/10 and Performance+ compatibility notes, extended
  latestdata diagnostics and optional site read endpoints.
- [Leonhard-Schwarz/ha_sonnenbatterie_v2](https://github.com/Leonhard-Schwarz/ha_sonnenbatterie_v2)
  — MIT License, copyright 2026 Leonhard Schwarz.
  Reference for the modern v2 read API, power-meter response shape, battery
  diagnostics and recorded response fixture.

The recorded fixture under tests/fixtures/responses.json is based on the
response sample distributed by Leonhard-Schwarz under the MIT license. The
upstream license texts are available in the linked repositories.

This integration has its own domain (sonnenbatterie_local) and does not
install or modify either upstream integration.
