# EasyKey for Home Assistant

See your **EasyKey** Wi-Fi door lock in Home Assistant: whether it is locked,
who opened it, and its activity history. It comes with a dashboard card.

> This is an unofficial integration that uses the EasyKey app's private cloud service.
> **Use it at your own risk.**

**The dashboard card**

| History and Lock | Inbox and Account |
|---|---|
| ![History and Lock tabs](docs/cards.png) | ![Inbox and Account tabs](docs/cards-admin.png) |

| Choose whose coming in to hear about | Turn alerts off for yourself |
|---|---|
| ![Choose people on the Lock tab](docs/choose-people.png) | ![My alerts on the Lock tab](docs/my-alerts.png) |

**The integration**

![The integration's page in Home Assistant](docs/integration.png)

| Lock | EasyKey account |
|---|---|
| ![The lock's page in Home Assistant](docs/device-lock.png) | ![The account's page in Home Assistant](docs/device-account.png) |

**The settings page**, for alerts and [permissions](docs/details.md#permissions)

![Alerts and permissions settings](docs/settings.png)

## Features

**From the official app:** lock state, battery, modes, history, key names, temporary PINs,
coercion alerts, official notifications, the inbox and firmware updates.

**Only here:**

- Home Assistant notifications with a switch for each alert, such as someone coming in or
  going out, the door left unlocked, the lock offline or a low battery
- Choosing whose coming in to hear about, quiet hours, and turning alerts off just for yourself
- Lock activity for your automations, and a sensor that shows in or out after an unlock
- When each fingerprint, access key and PIN was last used
- Choosing who can create PINs or manage the lock on the card
- Sharing the lock with another EasyKey account

**Like the app with Wi-Fi locks, it cannot** lock or unlock the door, change lock modes, add
or delete keys, or tell who went out.

## Supported locks

| Lock | Status |
|---|---|
| DDL702E | Tested |
| Other locks that connect directly to Wi-Fi and use the **EasyKey** app | Should work; please report your result |
| Camera or Bluetooth-only locks, locks behind a gateway, or with the EasyKey Plus or another app | Not supported |

## Before you start

- You need an EasyKey account that owns the lock, or that the lock is shared with.
- **EasyKey allows one signed-in device per account.** Setting this up signs your phone out
  of the app. To use both, [share the lock](docs/details.md#sharing-the-lock) with a second
  account for the phone.
- **Home Assistant 2026.12 or newer.** The newest version tested is 2026.12.3.

## Install

1. Add this repository to your Marketplace with this button. This needs a connected GitHub
   account.

   [![Open EasyKey in the Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=dannypv05261&repository=ha-easykey&category=integration)

   Or go to **Settings > Marketplace**, choose **Add from link** and enter
   `https://github.com/dannypv05261/ha-easykey`.
2. Install **EasyKey**.
3. Add it under **Settings > Devices & services**, or use this button:

   [![Set up EasyKey](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=easykey)

4. Enter your EasyKey email, your password, and the country you chose for the account.
5. Edit a dashboard, choose **Add card** and pick **EasyKey lock**.

To install by hand, copy `custom_components/easykey` into `/config/custom_components/` and
restart Home Assistant.

## Notifications

On the card's **Lock** tab, open **Home Assistant notifications**, turn on **HA Alerts** and
press **Choose devices**. [More about alerts](docs/details.md#notifications).

Alerts and automations can take up to a minute, and stop while Home Assistant is off or
signed out of EasyKey. Do not use this integration as an alarm system or as your only way to
know that the door is locked.

## More

[Dashboard card](docs/details.md#dashboard-card) ·
[Entities](docs/details.md#entities) ·
[Permissions](docs/details.md#permissions) ·
[Automation example](docs/details.md#automation-example) ·
[Actions](docs/details.md#actions) ·
[Firmware updates](docs/details.md#firmware-updates) ·
[Sharing the lock](docs/details.md#sharing-the-lock)

## Privacy and security

- Home Assistant talks only to the EasyKey cloud. Nothing is sent to this project.
- The password is not saved. The session is saved unencrypted, as is usual in Home
  Assistant, and gives access to the account until it ends. Protect Home Assistant's
  files and backups.
- At first, only administrators and automations can create PINs, change settings, share the
  lock or sign out. You can [allow others](docs/details.md#permissions).
- Every Home Assistant user can see the lock's entities, including its history and the
  owner's email. Disable the Owner sensor to hide the email.

## Troubleshooting

- **Changing the lock's Wi-Fi:** only the EasyKey app can do this, next to the lock. The
  steps are on the lock card.
- **No direct Wi-Fi lock found:** the log lists the device types on the account.
  7 is a camera lock, 2 a Bluetooth lock, 8 a gateway.
- **A lock you added later is missing:** wait an hour, or reload the integration.
- **The card is missing or old after an update:** reload the page.
- **Other problems:** download diagnostics from the integration's page and
  [open an issue](https://github.com/dannypv05261/ha-easykey/issues). They hold
  no account or lock identifiers. Never post passwords, PINs or files from `.storage`.

## Remove

Delete **EasyKey** under **Settings > Devices & services**, which also deletes the saved
session. Then remove it in the Marketplace and take the card off your dashboards.

## Development

```sh
podman build -t ha-easykey-test -f tests/Containerfile tests
podman run --rm --network none -v "$PWD":/work:ro ha-easykey-test -q
```

## Licence

[MIT](LICENSE). EasyKey is a trademark of its owner, used here only to
say what this integration works with.
