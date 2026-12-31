# EasyKey for Home Assistant: details

Start with the [README](../README.md). This page has the rest.

- [Finding locks](#finding-locks)
- [Dashboard card](#dashboard-card)
- [Entities](#entities)
- [Permissions](#permissions)
- [Notifications](#notifications)
- [Automation example](#automation-example)
- [Actions](#actions)
- [Firmware updates](#firmware-updates)
- [One signed-in device](#one-signed-in-device)
- [Sharing the lock](#sharing-the-lock)

## Finding locks

Every direct Wi-Fi lock on the account is added. One you add to EasyKey later appears
within about an hour.

Home Assistant may also offer the lock under **Discovered** if it sees one on your network.
This is known to work only for the model it was tested with.

## Dashboard card

- **History:** the activity log, 20 entries at a time, in the lock's local time.
- **Lock:** the lock, who is coming in or going out, its keys, alerts, settings, sharing and
  firmware. To use a temporary PIN, press `*`, the PIN, then `#` at the lock.
- **Inbox:** the messages EasyKey keeps for its own app, not Home Assistant's alerts.
- **Account:** the EasyKey account Home Assistant uses, its notification switch and sign-out.

Inbox, Account and all changes except **My alerts** need [permission](#permissions).

## Entities

| Entity | Notes |
|---|---|
| Lock | `on` is unlocked, `off` is locked; unknown while the lock is offline |
| Connectivity | Whether the EasyKey cloud sees the lock |
| Battery | Percent |
| Activity | Event for automations: unlocks, doorbell, alarms, wrong codes and more |
| Last activity, Last activity time | Attributes `method`, `user` and `key_number` |
| Last unlocked by | Key or method, for example "Fingerprint 3" |
| Last unlocked name | Name of that key; if it has none, the same as **Last unlocked by** |
| In or out | `out` after an unlock from inside (button, handle or by hand), `in` after any other, then `nothing` after the timeout. Another unlock starts the timeout again. Attributes `user`, `method`, `key_number` and `time` |
| In or out: timeout | 30 seconds at first, counted from when Home Assistant learns of the unlock |
| Defence Mode, Auto-lock, Inside Deadlock, Security mode | View only |
| Fingerprints, Access keys, PIN codes | Count; attribute `keys` has numbers, names, schedules and last use |
| Network, Wi-Fi signal | |
| IP address, MAC address | From your network, only with one lock. After a restart, they can take hours to appear |
| Voice, Language | View only |
| Firmware | Update for the lock and its Wi-Fi part; not for a lock shared with you |
| Official app notifications | See [Official notifications](#official-notifications) |
| Coercion alert | Switch |
| Official account notifications | See [Official notifications](#official-notifications). A change made in the app shows after the next sign-in or session renewal |
| HA Alerts | A device under the lock with the switches and limits of the [alerts](#ha-alerts) |
| HA Alerts switch | Off at first. On: enables and turns on every alert your lock supports. Off: disables them all |
| Owner | The email of the account that owns the lock |
| Access | What Home Assistant's account is to the lock: owner or guest |
| Signed in on | Home Assistant, or not |
| My devices, Guest devices | How many devices the account owns, and how many are shared with it |
| Sign out Home Assistant | See [One signed-in device](#one-signed-in-device) |

The method `handle` is what the phone notification calls "Indoor Infrared Sensor".

Lock state and activity are read every 60 seconds, the rest after a change and every 10
minutes, and firmware every 6 hours. Activity older than 10 minutes does not fire an event.
After the setup, the last use of each key takes up to 10 minutes to appear, from up to 1,000
log entries.

Entities your lock model has no use for are disabled, going by what the EasyKey cloud says.
It does not mention a doorbell or vibration alarm, so those alerts are enabled once the lock
reports one. You can also enable any of them yourself.

## Permissions

Choose who can do what behind the cog under **Settings > Devices & services > EasyKey**.
Administrators and automations can always do everything.

![Alerts and permissions settings](settings.png)

| Setting | At first | Controls |
|---|---|---|
| **Administrators only** | On | The integration's own entities and actions. Turn it off to let every Home Assistant user change settings, share the lock and create PINs there |
| **Lock card: can create temporary PINs** | Nobody else | Who gets **Temporary PIN** on the card |
| **Lock card: can manage everything else** | Nobody else | Who can make all other changes on the card, and sees its Inbox and Account tabs |

- The lists only control what the card offers, not who sees the entities or history. People on
  them can also use the same actions outside the card.
- The lists show people who are not administrators. Add them under **Settings > People**,
  allow them to log in and leave **Administrator** off.
- Only administrators can open these settings, choose the devices for alerts, or sign in
  again.
- After a change, the person reloads the page to see it.

## Notifications

There are two separate kinds. With both on, you can hear about the same event twice.

| | HA Alerts | Official notifications |
|---|---|---|
| Sent by | This integration | EasyKey |
| Arrive in | The Home Assistant app, on the devices you choose | The EasyKey app |
| Choice | A switch for each alert | On or off for all |
| While Home Assistant is off or signed out of EasyKey | Stop; you are told once when it is signed out | Still sent |

### HA Alerts

1. On the card's **Lock** tab, open **Home Assistant notifications** and turn on **HA Alerts**.
   Every alert your lock supports is then on.
2. As an administrator, press **Choose devices**. They need the Home Assistant app.
3. Turn off the alerts you do not want, and set how long the door may stay unlocked and the
   battery level.

Turning **HA Alerts** off and on again turns every supported alert back on.

- **Someone came in** and **Someone went out** go by how the lock was opened: a key or code
  means in; the inside button, the handle or by hand means out. The lock cannot tell who
  walked through, who went out, or whether the door was opened from inside for a visitor.
- **Choose people**, beside **Someone came in**, leaves out the people you turn off. Keys with
  the same name share one switch, so give different people different names. **Only some are
  on** means that some of a person's keys are off.
  - **Anyone else** is temporary PINs, the administrator PIN and other ways in.
  - **New keys** decides whether a key added later starts on, also one that gets the number of
    a deleted key.
- **My alerts** lets everyone turn alerts off on their own devices, without permission. Those
  are the chosen devices signed in to the Home Assistant app as the same user as the card.
- **Quiet hours** make alerts arrive without a sound, in Home Assistant's time zone. Security
  alarms, such as tampering or a wrong code, still ring unless you turn that off too.

An alert can take up to a minute; the offline alert waits 3 minutes, and another follows when
the lock is back. A device without a connection gets alerts later, for up to a day. While Home
Assistant cannot reach the EasyKey cloud, there are no alerts about the lock.

### Official notifications

Home Assistant only turns these on or off, for the EasyKey account it uses: **Official app
notifications** for this lock, **Official account notifications** for every lock and phone on
the account. They still reach a phone that Home Assistant has signed out.

**Coercion alert** is separate: EasyKey warns a contact you choose when a certain key is used.
It goes to the contact's EasyKey app, so use a contact with another account.

## Automation example

Turn on a light when fingerprint 3 opens the door:

```yaml
triggers:
  - trigger: state
    entity_id: event.front_door_activity
    not_from: unavailable
conditions:
  - condition: state
    entity_id: event.front_door_activity
    attribute: event_type
    state: unlocked
  - condition: state
    entity_id: event.front_door_activity
    attribute: key_number
    state: 3
  - condition: state
    entity_id: event.front_door_activity
    attribute: method
    state: fingerprint
actions:
  - action: light.turn_on
    target:
      entity_id: light.hall
```

To run something once while several people leave, use **In or out** with a timeout above 60
seconds: start when it changes to `out`, stop when it changes to anything else. The lock logs
one unlock when several people walk through one opening.

## Actions

All but `get_history` need [permission](#permissions), or an automation or script.

| Action | Notes |
|---|---|
| `easykey.rename_lock`, `easykey.rename_key` | |
| `easykey.get_history` | Returns 20 log entries per `page`, newest first |
| `easykey.get_messages` | Returns 20 inbox messages of the `lock` or `account`, newest first. For older ones, pass on the `before` it returned |
| `easykey.choose_people` | Whom **Someone came in** leaves out, as `ignored_keys`: a list such as `fingerprint_2`, `card_0`, `pin_1`, `other` and `new`, or an empty one |
| `easykey.create_temporary_pin` | Returns a PIN that opens the door for 30 minutes |
| `easykey.get_account` | Returns the email of the EasyKey account Home Assistant uses |
| `easykey.get_sharing`, `easykey.share_lock`, `easykey.unshare_lock`, `easykey.leave_lock` | See [Sharing the lock](#sharing-the-lock) |
| `easykey.get_coercion_alerts`, `easykey.set_coercion_alert`, `easykey.remove_coercion_alert` | Contact by EasyKey account email, or by `phone` and `country_code` |

A temporary PIN cannot be cancelled. A script or automation that creates one keeps it
in its trace.

## Firmware updates

![Firmware update dialog](update.png)

A new version appears with Home Assistant's other updates and needs
[permission](#permissions) to install. **Update** sends the request the app sends; the lock
then updates by itself, shown as in progress for 30 minutes at most. It refuses while the lock
is offline or below 30% battery.

Only checking for updates is tested on a real lock, as no update has been released since.
Install while you are at home with the door open and a mechanical key at hand, or use the
EasyKey app.

## One signed-in device

Signing in on the phone signs Home Assistant out, and the other way round. The lock's entities
are then unavailable until an administrator signs in again, on the card or under
**Settings > Devices & services**. **Sign out Home Assistant** frees the account before you use
the phone. To use both at once, [share the lock](#sharing-the-lock).

Home Assistant uses the password once and saves only the session, which it renews by itself.
A session not renewed for 30 days ends.

## Sharing the lock

Another person, or your own phone, can use the lock in the EasyKey app with a second EasyKey
account, while Home Assistant stays signed in to the first. Only the owner's account can share.

1. The person signs up in the EasyKey app with their own email.
2. Someone with [permission](#permissions) opens **Sharing** on the card's **Lock** tab and
   invites that email.
3. The person accepts in the EasyKey app.

- Access has no time limit. Remove the person to end it.
- If Home Assistant uses a guest's account, **Leave shared lock** gives up that access until
  the owner invites it again.
- People you share with see the lock's history, including who opened the door and when, and
  can create temporary PINs. Invite only those you would give a key.
- Each account has its own official notifications; guests use **Push setting** in the EasyKey
  app.
- The EasyKey app itself does not offer this for Wi-Fi locks, so a change at EasyKey may stop
  it working.
