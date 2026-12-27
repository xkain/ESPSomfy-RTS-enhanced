<p align="center">
  <img src="images/banner.png" alt="ESPSomfy-RTS Enhanced — Home Assistant integration" width="100%">
</p>

<!-- ha-marketplace:exclude-start -->
<p align="center">
  <a href="https://github.com/xkain/ESPSomfy-RTS-enhanced/releases"><img src="https://img.shields.io/github/release/xkain/ESPSomfy-RTS-enhanced.svg?style=for-the-badge" alt="GitHub Release"></a>
  <a href="https://github.com/xkain/ESPSomfy-RTS-enhanced/commits/main"><img src="https://img.shields.io/github/last-commit/xkain/ESPSomfy-RTS-enhanced?style=for-the-badge" alt="GitHub Activity"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/xkain/ESPSomfy-RTS-enhanced.svg?style=for-the-badge" alt="License"></a>
  <a href="https://github.com/xkain"><img src="https://img.shields.io/badge/maintainer-xkain-blue.svg?style=for-the-badge" alt="Project maintenance"></a>
  <a href="https://github.com/xkain/ESPSomfy-RTS-enhanced/stargazers"><img src="https://img.shields.io/github/stars/xkain/ESPSomfy-RTS-enhanced?style=for-the-badge&logo=github&color=blue" alt="GitHub stars"></a>
</p>

<p align="center">
  <a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=xkain&repository=ESPSomfy-RTS-enhanced&category=integration"><img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="Open this repository in your Home Assistant Marketplace"></a>
</p>
<!-- ha-marketplace:exclude-end -->

<p align="center">
  <a href="https://xkain.github.io/ESPSomfy-RTS/guide/en/home-assistant/"><b>Documentation</b></a> ·
  <a href="https://github.com/xkain/ESPSomfy-RTS"><b>ESPSomfy-RTS firmware</b></a> ·
  <a href="README_fr.md"><b>🇫🇷 Version française</b></a>
</p>

**Your Somfy RTS devices in Home Assistant, up to date even when someone presses a remote.** ESPSomfy-RTS Enhanced connects Home Assistant to an [ESPSomfy-RTS](https://github.com/xkain/ESPSomfy-RTS) device: your equipment, groups, scenes and schedules show up on their own, with their position. **Everything stays at home**: commands go to the device on your local network, and the device reports every change of state at once, with no account, no cloud and no polling.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/showcase-dark.webp">
    <img src="images/showcase-light.webp" alt="The integration in Home Assistant on desktop and phone: integration page, device and equipment pages, ESPSomfy RTS panel, scenes, schedules, backups" width="100%">
  </picture>
  <br>
  <sub>Eight views of the integration, on desktop and phone. <a href="https://xkain.github.io/ESPSomfy-RTS/guide/en/home-assistant/">Full details in the documentation →</a></sub>
</p>

> [!IMPORTANT]
> **What you need**
>
> - An **ESPSomfy-RTS device** running on your network, with its equipment already paired to the motors. To build and install one, see the [ESPSomfy-RTS firmware](https://github.com/xkain/ESPSomfy-RTS).
> - **Home Assistant 2026.8** or later. Installing from the built-in Marketplace needs **2026.11**; before that, use HACS.

## Features

- **All your equipment, nothing to type**: every piece of equipment and every group becomes a `cover` entity, with its position, the tilt of its slats and its favorite position (My).
- **The whole home in one go**: one entity sends a single command to every blind, curtain and roller shutter of the device.
- **A state you can trust**: a movement started from a physical remote, a schedule or the device's own interface shows up in Home Assistant at once.
- **The device's scenes**: each one becomes a Home Assistant scene, which the device plays itself.
- **Schedules, run from here**: enable, create or delete the device's schedules, including those that start a scene; their next and last runs are sensors.
- **A spare remote becomes a button**: declare it as a **trigger** on the device, and every press becomes a Home Assistant event, ready to start an automation.
- **A dedicated panel**: without opening the device's interface, rename a piece of equipment, move it to another room, set its travel and tilt times, invert its commands or its position; rename your groups or move them to another room, create a free group and choose its equipment, schedule and back up.
- **Backups without thinking about it**: on demand or on the days you choose, the last five kept, and a fresh copy slipped into every Home Assistant backup.
- **Firmware updates from Home Assistant**: the device updates like any other device, release notes included.
- **Found on its own**: the device is discovered on the network; on another network (VLAN), add it by its IP address.
- **Protected? No problem**: the integration signs in with the device's PIN or password, and asks again if it changes.
- **Coming from the original integration?** A guided takeover keeps your entities, their names and their history.
- **In your language**: the integration and its panel speak the firmware's fourteen languages: Czech, Danish, Dutch, English, French, German, Hungarian, Italian, Polish, Portuguese, Spanish, Swedish, Turkish and Ukrainian.

## Detailed features

> [!TIP]
> <details>
> <summary><b>Show the technical details</b></summary>
>
> #### What the integration creates
>
> | Home Assistant device | What it carries |
> | --- | --- |
> | **The ESPSomfy-RTS device** | the **Whole home** entity, scenes, `Restart`, `Backup` and `Download backup` buttons, firmware update, diagnostic sensors, last backup |
> | **A piece of equipment** | its `cover` entity (or its dry contact switch), its **Sunlight** and **Wind** sensors, the **Sun sensor** switch, the signal strength of its linked remotes, its schedules |
> | **A group** | its `cover` entity, its sun and wind sensors, its schedules |
> | **A trigger** (remote declared on the device) | an `event` entity, with the key pressed and the strength of the received signal |
>
> Areas follow rooms: when it is created, a piece of equipment gets the area named after its room, and an area changed in Home Assistant moves it to the room of the same name on the device. A rename made on the device is followed; an addition or a removal reloads the integration on its own.
>
> #### Actions
>
> All of them are called as `espsomfy_rts_enhanced.<action>`.
>
> | Domain | Actions |
> | --- | --- |
> | **Movement** | `open_shade`, `close_shade`, `stop_shade`, `set_shade_position`, `tilt_open`, `tilt_close`, `set_tilt_position` |
> | **Calculated position** | `set_current_position`, `set_current_tilt_position`: correct the display after a movement the device missed, without transmitting anything |
> | **Radio** | `send_command`, `send_step_command`, `set_my_position` |
> | **Somfy sensors** | `set_sunny`, `set_windy` |
> | **Schedules** | `create_schedule`, `create_scene_schedule`, `delete_schedule` |
> | **Device** | `reboot`, `backup`, `delete_backups` |
>
> #### The ESPSomfy RTS panel
>
> Six tabs: **Equipment**, **Groups**, **Scenes**, **Schedules**, **Backups** and **Device**. It opens from the button at the top of the integration page, next to **Add hub**, in **Settings › Devices & services**; a switch in the Device tab adds it to the sidebar. Administrators only. Its cards show state and settings; clicking a name opens Home Assistant's control dialog.
>
> - **Equipment**: name, room, up and down travel times, tilt time, inverted commands and inverted position.
> - **Groups**: name, room and type. With firmware v3, a free group is created here and its members are ticked in a list; the first group of a device is created in its interface. The members of a paired group are linked in the device interface, which pairs them with the group.
>
> #### Backups and updates
>
> - A backup is a file stored in Home Assistant's configuration; the five most recent are kept.
> - Before every Home Assistant backup, each device backs up its configuration. A device that is busy, offline or moving is skipped, and the Home Assistant backup still completes.
> - Firmware updates go through the device's `update` entity. A **developer channel**, in the options, also offers the latest development build.
>
> #### Diagnostics and warnings
>
> - Device sensors: network, Wi-Fi or Ethernet, memory, time of the last restart and, with firmware v3, its cause. It is translated: power cut, crash, safety restart, or the device's own preventive restart.
> - Diagnostics are downloaded from the device page, to attach to a bug report.
> - **Warnings** show up in Home Assistant's repairs when something is left for you to do: finish the takeover of the original integration, or update by hand a firmware that Home Assistant cannot update.
>
> #### How it works
>
> Commands go to the device over HTTP; state comes back over a WebSocket connection the device keeps open. Only firmware updates and their release notes need Internet access.
>
> </details>

## What you can do with it

The device already opens and closes at set times or with the sun. Home Assistant brings what it cannot see on its own:

- **Keep cool**: above 26 °C in the living room, and when the sun is on the south side, lower the blinds on that side to 30 %.
- **Protect awnings**: when the weather station reports gusts, `set_windy` retracts them, like a Somfy wind sensor.
- **Clear the exits**: when a smoke detector goes off, open everything with the **Whole home** entity (firmware v3).
- **Close up when you leave**: when the last phone leaves home, close the ground floor.
- **Open the gate as you arrive**: when your phone comes within 100 m of home, open the gate. The Home Assistant app on the phone just needs to share its location.
- **Wake up a forgotten remote**: a press on its My key turns on the hallway lights.

Complete, commented recipes are in [Automation recipes](https://xkain.github.io/ESPSomfy-RTS/guide/en/home-assistant/automations/).

## Firmware v2 or v3

The integration works with both firmware lines. Only the features below differ from one to the other:

| Feature | Firmware v2 | Firmware v3 |
| --- | --- | --- |
| **Whole home** entity | no | yes |
| My position already learned by the motor, copied without transmitting | no | yes |
| Separate tilt times going up and going down | no, a single one | yes |
| Schedules and scenes | no | yes |
| Signal strength of linked remotes | no | yes |
| Triggers | no | yes |
| Cause of the last restart | no | yes |
| Preventive restart, at a set time or on low memory | no | yes |

## Install in 3 steps

1. **[Install the integration](https://xkain.github.io/ESPSomfy-RTS/guide/en/home-assistant/installation/#install)**: in the Marketplace (HACS before 2026.11), search for **ESPSomfy-RTS Enhanced**, download it, then restart Home Assistant. On GitHub, the blue button at the top of this page takes you straight there.
   *By hand: copy `custom_components/espsomfy_rts_enhanced/` into Home Assistant's `config/custom_components/` folder, then restart.*
2. **[Add the device](https://xkain.github.io/ESPSomfy-RTS/guide/en/home-assistant/installation/#add)**: it shows up in **Settings › Devices & services**, ready to configure. Otherwise, add **ESPSomfy-RTS Enhanced** and give its IP address.
3. **[Enter the PIN or password](https://xkain.github.io/ESPSomfy-RTS/guide/en/home-assistant/installation/#security)**, if the device is protected.

Your equipment, groups and scenes show up at once.

### Using the original integration?

If the device is already in Home Assistant through rstrouse's original integration (`espsomfy_rts`), install ESPSomfy-RTS Enhanced and add the device: it offers to **take over** its entities or to add it alongside. The takeover asks you to disable the old entry, then shows a summary to approve. You can go back at every step, and nothing is changed before you approve.

Your entities keep their ID, their displayed name and their history; the device keeps its name and area. Only the sun and wind entities can change name, if you had renamed them or their equipment. Equipment taken over keeps its name even if you later rename it on the device: clear its name in Home Assistant to follow the device again.

The domain changes: a warning lists the automations and scripts that still call `espsomfy_rts.<action>`, and goes away once those calls are fixed and the old entry is deleted.

## Limits to know

- **RTS is a one-way radio**: the motor does not say where it is. The position is calculated from travel times; a movement the device did not hear throws it off, and `set_current_position` corrects it.
- **A target equal to the displayed position transmits nothing**: if the display is wrong, correct it first.
- **Stop is the My key**: on a device at rest, it sends it to its favorite position, like a Somfy remote. A single-button garage door or gate gets nothing at rest.

The details are in [Pitfalls and limits](https://xkain.github.io/ESPSomfy-RTS/guide/en/home-assistant/pitfalls-and-limits/).

## Need help?

- **The documentation** for the integration is in the [Home Assistant](https://xkain.github.io/ESPSomfy-RTS/guide/en/home-assistant/) tab of the project site, in English and French.
- **A question**: ask it in the [discussions](https://github.com/xkain/ESPSomfy-RTS/discussions).
- **A bug**: [open an issue](https://github.com/xkain/ESPSomfy-RTS-enhanced/issues), with the Home Assistant version, the firmware version and the device's diagnostics (device page › **Download diagnostics**).

## License and thanks

This integration carries on [the original integration](https://github.com/rstrouse/ESPSomfy-RTS-HA) by Robert Strouse (rstrouse), creator of ESPSomfy-RTS. It is released into the public domain: see [LICENSE](LICENSE).
