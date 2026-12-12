# DL-10 Firmware Release Notes

## Version 3.2 — March 2026

- New: dry-running detection based on the motor power curve. Before 3.2, dry running was detected only through the optional inlet pressure sensor.
- Improved: display brightness can be adjusted.

## Version 3.1 — September 2025

- Fixed: false E07 communication errors when the Modbus master polls faster than every 100 ms.

## Version 3.0 — April 2025

- New: Modbus RTU interface.
- Known issue: false E07 errors (fixed in 3.1).

## How to update

Download the firmware file from the customer portal, copy it to a USB stick and insert it in the controller while it is powered on. The update takes about 4 minutes. Do not switch off the controller during the update.
