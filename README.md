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

**From the official app:** lock state, battery, modes, activity history, key names, temporary
PINs, coercion alerts, official notifications, the inbox and firmware updates.

**Additional features, not in the official app:**

- Home Assistant notifications with a switch for each alert, sent through the Home Assistant app
  to the phones, tablets and computers you choose
- Alerts when someone comes in or goes out, worked out from how the lock was opened, and a
  choice of whose coming in you want to hear about, with one switch for all keys of a person
- Everyone can turn off alerts for their own devices, without changing what others get
- A sensor that shows in or out for a while after an unlock, for automations
- Alerts when the door is left unlocked, the lock goes offline or the battery is below your level
- Quiet hours, when alerts arrive without a sound
- Lock activity you can use in your own Home Assistant automations, such as turning on a light
  when a certain fingerprint opens the door
- When each fingerprint, access key and PIN was last used
- Choosing who can create PINs or manage the lock on the card
- Sharing the lock with another EasyKey account, which the app does not offer for Wi-Fi locks
- A dashboard card for the whole household, without sharing the EasyKey account

**Like the EasyKey app with Wi-Fi locks, it cannot:**

- Lock or unlock the door remotely
- Change lock modes
- Add or delete fingerprints, access keys and PINs
- Tell who went out, as the lock does not report that

## Supported locks

Locks that connect directly to Wi-Fi and use the **EasyKey** app.

| Lock | Status |
|---|---|
| DDL702E | Tested |
| Other direct Wi-Fi models | Should work; please report your result |
| Locks with a camera, Bluetooth-only locks, locks behind a gateway | Not supported |
| Locks that use the EasyKey Plus app or another app | Not supported |

## Before you start

- You need an EasyKey account that owns the lock, or that the lock is shared with.
- **EasyKey allows one signed-in device per account.** Setting this up signs your phone out
  of the EasyKey app. To use both, [share the lock](docs/details.md#sharing-the-lock) with a
  second account for the phone.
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

| | HA Alerts | Official notifications |
|---|---|---|
| Sent by | This integration | EasyKey |
| Arrive in | The Home Assistant app, on the devices you choose | The EasyKey app |
| Choice | A switch for each alert | On or off for all |

To start HA Alerts, open **Home Assistant notifications** on the card's **Lock** tab, turn on
**HA Alerts** and press **Choose devices**. They stop while Home Assistant is off or signed
out of EasyKey. [More about both kinds](docs/details.md#notifications).

Alerts and automations can take up to a minute. Do not use this integration as an alarm
system or as your only way to know that the door is locked.

## More

- [Entities](docs/details.md#entities), [actions](docs/details.md#actions) and an
  [automation example](docs/details.md#automation-example)
- [Sharing the lock](docs/details.md#sharing-the-lock)
- [Firmware updates](docs/details.md#firmware-updates)
- [Full list of features](docs/details.md#from-the-app-and-added-by-this-integration)

## Privacy and security

- Home Assistant talks only to the EasyKey cloud. Nothing is sent to this project.
- The password is not saved. The session is saved unencrypted, as is usual in Home
  Assistant, and gives access to the account until it ends. Protect Home Assistant's
  files and backups.
- By default, only Home Assistant administrators and automations can create PINs, change
  settings or alerts, share the lock or sign out. You can
  [allow other users](docs/details.md#permissions). Everyone can turn alerts off for their
  own devices.
- Every Home Assistant user can see the lock's entities, including its history and the
  owner's email. Disable the Owner sensor to hide the email.

## Troubleshooting

- **Changing the lock's Wi-Fi:** only the EasyKey app can do this, next to the lock. The
  steps are on the lock card.
- **No direct Wi-Fi lock found:** the log lists the device types on the account.
  7 is a camera lock, 2 a Bluetooth lock, 8 a gateway.
- **A lock you added to the account later is missing:** wait an hour, or reload the
  integration.
- **The card is missing or old after an update:** reload the page.
- **Other problems:** download diagnostics from the integration's page and
  [open an issue](https://github.com/dannypv05261/ha-easykey/issues). They hold
  no account or lock identifiers. Never post passwords, PINs or files from `.storage`.

## Remove

Delete **EasyKey** under **Settings > Devices & services**, which also deletes
the saved session, then remove it in the Marketplace and take the card off your
dashboards. You can sign in on your phone again at any time.

## Development

```sh
podman build -t ha-easykey-test -f tests/Containerfile tests
podman run --rm --network none -v "$PWD":/work:ro ha-easykey-test -q
```

## Licence

[MIT](LICENSE). EasyKey is a trademark of its owner, used here only to
say what this integration works with.
