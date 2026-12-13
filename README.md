# sonnenbatterie_local

Private Home Assistant custom integration for local sonnenBatterie JSON API v2 monitoring.

**Development status: 0.2.0.** The integration is read-only. No API write methods,
buttons, selects or number controls are implemented. The exact build
1.40.5.4514362 has not yet been tested on the owner's physical battery.

## Scope of this combined integration

The implementation consolidates the documented sensor coverage of:

- [mrpointblue/sonnenBatterie-Integration](https://github.com/mrpointblue/sonnenBatterie-Integration)
- [Leonhard-Schwarz/ha_sonnenbatterie_v2](https://github.com/Leonhard-Schwarz/ha_sonnenbatterie_v2)

It uses a new Home Assistant domain, sonnenbatterie_local, and does not modify
or replace either upstream integration.

## API resources

| Resource | Purpose | Polling |
| --- | --- | --- |
| /api/v2/status | Main energy flow, SOC, battery state and operating mode | Every update |
| /api/v2/inverter | PV values, inverter temperature, AC values | Every update |
| /api/v2/powermeter | Meter channels, phase values and kWh counters | Every update |
| /api/v2/battery | Battery voltage/current, cell min/max, capacity, cycles, alarms | Every update |
| /api/v2/configurations | Firmware, module count and inverter rating | At startup, then every 10 min |
| /api/v2/latestdata | Optional controller/BMS status and status-bit groups | Every 2 min |
| /api/v2/site/limits | Optional site limit readback | Every 10 min |
| /api/v2/site/setpoint | Optional AC setpoint readback | Every 10 min |

The main /status request is unauthenticated in the referenced API implementation.
Other resources use the Auth-Token HTTP header. A token is only stored in the
Home Assistant config entry; it must never be committed to this repository.

Optional diagnostic resources can return 404/500 on models or firmware that do
not expose them. Their failure does not disable core energy sensors. Missing
values remain unknown; they are never replaced with zero.

## Sensor coverage

- Energy flow: house consumption, PV production, grid flow/import/export,
  battery AC power, charge/discharge split, USOC and RSOC.
- Status: apparent power, timestamp, battery state, system status, operating mode, backup buffer,
  discharge permission and flow flags.
- Inverter: PV power/current/voltage, AC current/frequency and temperature.
- Battery: cycles, DC voltage/current, charge/discharge current limits,
  cell temperature and voltage min/max (including module min/max), Ah/Wh capacity, SOH and module nominal capacity.
- Configuration: module count, installed capacity, inverter max power and
  software version.
- Power meters: dynamically discovered production/consumption channels,
  three-phase power/current/voltage and imported/exported energy counters.
- Optional diagnostics: BMS/controller/inverter state, status-bit groups,
  site charge/discharge limits and AC setpoint readback.

Power-meter entities are keyed by meter device ID, channel and direction rather
than array position, so a reordered API response does not swap their readings.
Power-meter phase and energy diagnostics are disabled by default in Home
Assistant; enable only the entities needed for dashboards or the Energy panel.

## Compatibility evidence and limits

Both upstream repositories document API v2 resources. The current recorded
sample fixture in tests/fixtures/responses.json reports DE_Software: 1.40.5
and contains status, battery, inverter, powermeter and configurations data.
This is useful evidence for the 1.40.5 firmware family, but it does not prove
compatibility with the complete build string 1.40.5.4514362 or with every
eco 10 Performance+ hardware option.

The mrpointblue project explicitly lists sonnenBatterie 10 Performance+ as
known hardware. Real-hardware validation is still required for this exact
battery and firmware build, especially optional latestdata and site resources
and the sensor sign conventions.

## Installation during development

Copy custom_components/sonnenbatterie_local into Home Assistant's
/config/custom_components/ directory, restart Home Assistant, then use
Settings → Devices & services → Add integration → sonnenBatterie Local.

Enter the battery's private LAN IP/hostname, local API read token and polling
interval. The integration accepts private LAN IP addresses and .local
hostnames only; it blocks public hosts so the Auth-Token is not sent to an
internet destination.

This repository is private. The standard HACS and Home Assistant Marketplace
custom-repository flow requires a public GitHub repository, so it cannot install
this private repository directly. The HACS-compatible folder structure and
hacs.json are retained for future use, but installation while private is manual:
copy custom_components/sonnenbatterie_local into /config/custom_components/,
then restart Home Assistant. A separate private-repository installer using a
scoped GitHub read token is a possible later option; it is not included here.

## Validation

Install requirements_test.txt, then run ruff check . and pytest -q.

GitHub Actions runs Ruff, pytest, Home Assistant hassfest and HACS validation.

## Safety

This release is read-only. The API client intentionally has no PUT, POST
or DELETE method. Control support will be developed separately after
read-only mappings are verified on the physical battery, with explicit opt-in,
range validation, command timeouts and fail-safe tests.

## Attribution

See NOTICE.md for the upstream project references and licenses.
