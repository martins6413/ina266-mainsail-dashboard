# INA266 Power for Mainsail

Adds a live INA226 power-monitor panel to the Mainsail dashboard. The panel
displays bus voltage, current, power, and shunt voltage. It is integrated with
Mainsail's native dashboard settings, so it can be shown, hidden, and
reordered like other panels.

The display title is **INA266 Power** (as requested); the Klipper object is
named `ina226 power`.

![INA266 Power panel](screenshot.png)

*Example screenshot; readings are live and will vary.*

## Requirements

- Mainsail `v2.19.0`
- Klipper object `[ina226 power]`
- Browser access to Moonraker on the same hostname at port `7125`

## Install

Copy the package to the printer and run:

```sh
python3 install.py --root /home/pi/mainsail --check
python3 install.py --root /home/pi/mainsail --install
```

Then refresh Mainsail. The panel is visible by default. Adjust its visibility
and position under **Settings → Dashboard**.

## Roll back

The installer prints a timestamped backup directory. Restore it with:

```sh
python3 install.py --root /home/pi/mainsail --rollback /home/pi/mainsail/.ina266-backups/<timestamp>
```

The backup contains the prior `index.html`, Mainsail bundle, and panel script.

## Compatibility notes

Mainsail does not expose a public API for third-party dashboard panel
registration. This installer therefore patches the compiled Mainsail bundle.
It checks the exact version and expected code anchors, makes a backup, and
refuses to patch an unknown bundle. A Mainsail update may replace the patch;
verify compatibility before reinstalling.

This community add-on is not affiliated with the Mainsail project. The package
contains no printer IP address, printer configuration, credentials, or backup
data.

## License

Copyright (C) 2026 INA266 Power Dashboard contributors.

Licensed under GPL-3.0-only. See [LICENSE](LICENSE). Mainsail remains the
separate project of its respective contributors.
