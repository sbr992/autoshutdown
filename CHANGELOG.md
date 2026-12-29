# Deluge Autoshutdown Changelog

## 2.2.1 — Deluge 2.2 community port (testing)

- Ported the desktop preferences to GTK3 and the daemon plugin to Python 3.
- Added restart, a configurable delay, cancellation on new downloads and queue checks.
- Disabled automatic power actions on first install or migration.
- Included a downloadable egg and simulated tests. Live testing is still needed.

## [1.5.0] - 2018-09-12
### Added
- A 'once' option to disable further actions after action completed.

### Fixed
- Unhandled error with new config.

## [1.4.0] - 2015-11-28
### Fixed
- A dbus issue with login1 on Linux systems.

## [1.3.0] - 2015-09-15
### Added
- A 'Do Nothing' option so you can keep the plugin enabled.
- Support for systemd.logind.

### Fixed
- Disabling plugin would still shutdown.

## [1.2.0] - 2014-12-03
### Fixed
- Windows import error.

