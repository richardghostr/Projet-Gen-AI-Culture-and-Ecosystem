# Troubleshooting Guide — AP-60 with DL-10 Controller

The DL-10 display shows an error code when it stops the pump.

## E01 — Dry running

Cause: the inlet pressure is too low or the pump has lost its prime.
Action: check that the suction valve is open and the tank is not empty, then prime the pump again before restarting.

## E04 — Motor overtemperature

Cause: the motor winding temperature has exceeded 120 °C.
Action: let the motor cool down for at least 30 minutes, check the ventilation and the ambient temperature (maximum 40 °C), then restart.

## E07 — Communication loss

Cause: the Modbus RTU link has not received a message for more than 10 seconds.
Action: check the cable and the bus termination resistor. Firmware versions before 3.1 can show E07 by mistake; update the firmware.

## Pump runs but gives no flow

Check the direction of rotation and look for air in the suction pipe.

## Other codes

For any other code, note the code and the serial number and contact technical support.
