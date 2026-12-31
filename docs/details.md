# EasyKey for Home Assistant: details

Start with the [README](../README.md). This page has the rest.

- [From the app, and added by this integration](#from-the-app-and-added-by-this-integration)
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

## From the app, and added by this integration

**Added by this integration.** The EasyKey app does not have these:

| Extra feature | What it does |
|---|---|
| HA Alerts | Home Assistant notifications with a switch for each alert, sent through the Home Assistant app to the devices you choose; the EasyKey app has one switch for all |
| Someone came in, Someone went out | Worked out from how the lock was opened; it cannot tell who went out |
| Choose people | Leaves out the people whose coming in you do not want to hear about |
| My alerts | Everyone can turn alerts off for their own devices |
| In or out | A sensor that shows in or out for a while after an unlock |
| Door left unlocked | Alerts after a time you set |
| Lock offline and back online | Alerts when the cloud loses the lock, and when it returns |
| Battery below a level | Alerts at a level you set |
| Signed out of EasyKey | Alerts when Home Assistant loses its sign-in |
| Use in automations | Lock activity can start your own Home Assistant automations |
| Fits your lock model | Hides what the lock does not have, and shows it once the lock proves otherwise |
| Quiet hours | Alerts arrive without a sound between two times you set |
| Last use of each key | When each fingerprint, access key and PIN last opened the door |
| Permissions | Choose who can create PINs or manage the lock on the card |
| Sharing the lock | Invites another EasyKey account; the app does not offer this for Wi-Fi locks |
| Dashboard card | The lock and its history for the whole household, without sharing the account |

**From the EasyKey app,** shown or changed through its cloud:

- Lock state, battery, Wi-Fi signal, lock modes, voice and language
- Activity history, and the names and schedules of keys
- Renaming the lock and its keys
- 30-minute temporary PIN
- Coercion alerts and their contacts
- Official notifications, on or off for the lock or the whole account
- The app's inbox, to read
- Firmware updates

The extras run in Home Assistant, not in the lock or the app. They stop while Home
Assistant is off or signed out of EasyKey; you are alerted once when it is signed out.

## Finding locks

Every direct Wi-Fi lock on the account is added. One you add to EasyKey later appears
within about an hour.

Before the setup, Home Assistant may also offer the lock by itself under **Discovered**, if
it sees one on your network. You still sign in. This recognizes the Wi-Fi part of the one
lock it was tested with, so other models may not show up.

## Dashboard card

Edit a dashboard, choose **Add card** and pick **EasyKey lock**. It has four tabs:

- **History** lists the activity log from the cloud, 20 entries at a time, in the lock's
  local time. The card opens here.
- **Lock** shows the lock, who is coming in or going out, its keys, settings and firmware.
  People with [permission](#permissions) can also rename keys, set coercion alerts, choose
  whose coming in gives an alert, share the lock and create a temporary PIN. At the lock,
  press `*`, the PIN, then `#`. Everyone can turn alerts off for their own devices under
  **My alerts**.
- **Inbox** lists the messages EasyKey keeps for its own app, about the lock or about the
  account, such as another device signing in. It needs [permission](#permissions), and
  Home Assistant's own alerts are not in it.
- **Account** shows the EasyKey account Home Assistant uses, its number of devices and its
  notification switch, and signs Home Assistant out. It needs [permission](#permissions).

The integration loads the card itself. After an update, reload the page if the card is
missing or old.

## Entities

The integration adds a page for each lock and one for the EasyKey account, under
**Settings > Devices & services > EasyKey**.

| Entity | Notes |
|---|---|
| Lock | `on` is unlocked, `off` is locked; unknown while the lock is offline |
| Connectivity | Whether the EasyKey cloud sees the lock |
| Battery | Percent |
| Activity | Event for automations: unlocks, doorbell, alarms, wrong codes and more |
| Last activity, Last activity time | Attributes `method`, `user` and `key_number` |
| Last unlocked by | Key or method, for example "Fingerprint 3" |
| Last unlocked name | Name of that key; if it has none, the same as **Last unlocked by** |
| In or out | Added by this integration: `out` after an unlock from inside (inside button, handle or by hand), `in` after any other, then `nothing` after the timeout. Another unlock starts the timeout again. Attributes `user`, `method`, `key_number` and `time` are of the latest unlock. Unavailable while the lock is offline |
| In or out: timeout | Added by this integration: 30 seconds at first, counted from when Home Assistant learns of the unlock. Above 60, people leaving shortly after each other count as one group |
| Defence Mode, Auto-lock, Inside Deadlock, Security mode | View only |
| Fingerprints, Access keys, PIN codes | Count; attribute `keys` has numbers, names, schedules and last use |
| Network, Wi-Fi signal | |
| IP address, MAC address | Added by this integration, from what Home Assistant sees on your network. Only with one lock, and unknown after each restart until Home Assistant sees it again, which can take hours |
| Voice, Language | View only |
| Firmware | Update for the lock and its Wi-Fi part; not for a lock shared with you |
| Official app notifications | Switch for this lock's messages in the EasyKey app. See [Official notifications](#official-notifications) |
| Coercion alert | Switch |
| Official account notifications | The same for every lock and phone on the account. Home Assistant learns of a change made in the app when it next signs in or renews its session |
| HA Alerts | Added by this integration: a device under the lock with a switch for each [alert](#ha-alerts), one for all of them, two limits and the quiet hours |
| HA Alerts switch | Added by this integration, on the lock's own page and off at first. On: enables the entities of every alert your lock supports and turns those alerts on. Off: turns all alerts off and disables their entities |
| Owner | The email of the account that owns the lock |
| Access | What Home Assistant's account is to the lock: owner or guest |
| Signed in on | Home Assistant, or not |
| My devices, Guest devices | How many devices the account owns, and how many are shared with it |
| Sign out Home Assistant | See [One signed-in device](#one-signed-in-device) |

The method `handle` is what the phone notification calls "Indoor Infrared Sensor".

Lock state and activity are read every 60 seconds. The rest is read after a change
or activity, and every 10 minutes, and firmware is checked every 6 hours. Activity
older than 10 minutes, such as from while the phone was signed in, does not fire an
event.

The last use of each key comes from the activity log. The first time, Home Assistant
looks back through up to 1,000 entries, which takes up to 10 minutes.

Entities your lock model has no use for are disabled. This follows what the EasyKey
cloud says about the model. It says nothing about a doorbell or vibration alarm, so
those alerts stay disabled until the lock reports one, and are then enabled
automatically. You can enable any of them yourself on the device page.

## Permissions

Choose who can do what behind the cog under **Settings > Devices & services > EasyKey**.
Administrators and automations can always do everything.

![Alerts and permissions settings](settings.png)

| Setting | At first | Controls |
|---|---|---|
| **Administrators only** | On | The integration's own entities and actions. Turn it off to let every Home Assistant user change settings, share the lock and create PINs there |
| **Lock card: can create temporary PINs** | Nobody else | Who gets **Temporary PIN** on the card |
| **Lock card: can manage everything else** | Nobody else | Who can change names, alerts, settings and firmware, share the lock and sign out on the card, and sees its Inbox and Account tabs |

- Everyone can turn alerts off for their own devices, under **My alerts** on the card.
- The lists only control what the card offers. They do not hide the lock's entities or history.
- The card uses the integration's actions, so a person on a list can also use the same ones
  outside the card.
- The lists show people who are not administrators. Add them under **Settings > People**,
  allow them to log in and leave **Administrator** off.
- Only administrators can open these settings, choose the devices for alerts, or sign in
  again.
- After a change, the person reloads the page to see it.

## Notifications

There are two separate kinds. You can use either or both; with both on, you can hear about
the same event twice.

| | HA Alerts | Official notifications |
|---|---|---|
| Sent by | This integration, through Home Assistant | EasyKey |
| Arrive in | The Home Assistant app, on the devices you choose | The EasyKey app |
| Choice | A switch for each alert | On or off for all |
| On the card | **Lock** tab > **Home Assistant notifications** | **Lock** tab > **Settings**, and the **Account** tab |
| While Home Assistant is off or signed out of EasyKey | Stop; you are told once when it is signed out | Still sent |

### HA Alerts

Home Assistant can notify your phones, tablets and computers about the lock:

1. On the card's **Lock** tab, open **Home Assistant notifications** and turn on **HA Alerts**.
   Every alert your lock supports is then on.
2. Press **Choose devices** there, as an administrator. They need the Home Assistant app.
   The same choice is behind the cog under **Settings > Devices & services > EasyKey**.
3. Turn off the alerts you do not want. There you also set how long the door may stay
   unlocked, and the battery level. **All alerts** turns every alert on or off at once,
   and **Turn all off** appears beside it while only some are on; it does not remember
   the choice you had before.

**Quiet hours** make alerts arrive without a sound between two times, in Home
Assistant's time zone. Security alarms, such as tampering or a wrong code, still ring
unless you turn that off too.

An alert stays on the device until you dismiss it. A device without a connection gets it
later, for up to a day.

The same switches are on the lock's **HA Alerts** page under **Devices & services**. While
**HA Alerts** is off, everything on that page is disabled. Turning it off and on again
turns every supported alert back on, and keeps the people you chose.

**Someone came in** and **Someone went out** go by how the lock was opened: a key or code
means in; the inside button, the handle or by hand means out. The lock cannot tell who
walked through, or whether the door was opened from inside for a visitor.

**Choose people**, beside **Someone came in** on the card, leaves out the fingerprints,
access keys and PINs you turn off, such as your own. Those with the same name share one
switch, so give different people different names. **Anyone else** stands for temporary
PINs, the administrator PIN and other ways in. **New keys** is on at first: a key added
later then gives an alert, also when it gets the number of a deleted one. Turn it off to
have new keys start turned off; you can turn each on in the list. A person with both kinds
shows as off, with **Only some are on**; turning the switch on turns on all their keys. There
is no such choice for going out, as the lock does not report who did.

![Choosing whose coming in to hear about](choose-people.png)

**My alerts** on the card's **Lock** tab is for everyone, without any permission. It lists the
alerts that are on for the home. Turning one off stops it on your own devices only: those
where you are signed in to the Home Assistant app with the same user as on the card. People
who share a user share this choice too. The other settings are the same for everyone.

![Turning alerts off for yourself](my-alerts.png)

An alert can take up to a minute. The offline alert waits 3 minutes, and a second one
follows when the lock is back. When Home Assistant is signed out of EasyKey, or cannot
reach its cloud, there are no alerts about the lock.

### Official notifications

EasyKey sends these to its own app. Home Assistant only turns them on or off:

| Switch | Applies to |
|---|---|
| **Official app notifications** | This lock, for the EasyKey account Home Assistant uses |
| **Official account notifications** | Every lock and phone on the EasyKey account Home Assistant uses |

They still reach a phone that Home Assistant has signed out. They do not affect HA Alerts,
and HA Alerts do not affect them.

**Coercion alert** is separate again: EasyKey warns a contact you choose when a certain key
is used. It goes to the contact's EasyKey app, so use a contact with another account.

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

It can run up to a minute after the door opens. Do not use this integration as an
alarm system or as your only way to know that the door is locked.

To run something once while several people leave, use **In or out** with a timeout above
60 seconds: start when it changes to `out` and stop when it changes to anything else. To
run it again for each unlock, use **Activity** as above. The lock logs one unlock when
several people walk through one opening.

## Actions

All but `get_history` need [permission](#permissions), or an automation or script.

| Action | Notes |
|---|---|
| `easykey.rename_lock`, `easykey.rename_key` | |
| `easykey.get_history` | Returns 20 log entries per `page`, newest first |
| `easykey.get_messages` | Returns 20 inbox messages of the `lock` or `account`, newest first. For older ones, pass on the `before` it returned |
| `easykey.choose_people` | Sets whose unlocks **Someone came in** leaves out, as `ignored_keys`: a list such as `fingerprint_2`, `card_0`, `pin_1`, `other` and `new`. An empty list means nobody |
| `easykey.create_temporary_pin` | Returns a PIN that opens the door for 30 minutes |
| `easykey.get_account` | Returns the email of the EasyKey account Home Assistant uses |
| `easykey.get_sharing`, `easykey.share_lock`, `easykey.unshare_lock`, `easykey.leave_lock` | See [Sharing the lock](#sharing-the-lock) |
| `easykey.get_coercion_alerts`, `easykey.set_coercion_alert`, `easykey.remove_coercion_alert` | Contact by EasyKey account email, or by `phone` and `country_code` |

A temporary PIN cannot be cancelled. A script or automation that creates one keeps it
in its trace.

## Firmware updates

![Firmware update dialog](update.png)

A new version appears with Home Assistant's other updates. **Update** sends the
request the app sends; the lock then updates by itself. Home Assistant shows it as in
progress until the lock reports the new version, or for 30 minutes at most. It
refuses while the lock is offline or below 30% battery, and needs
[permission](#permissions).

Checking for updates is tested on a real lock. Installing one is not, as none has been
released since. Install while you are at home with the door open and a mechanical key at
hand, or use the EasyKey app.

## One signed-in device

EasyKey allows one signed-in device per account: signing in on the phone signs
Home Assistant out, and the other way round. This can take a while to show. The lock's
entities are then unavailable until an administrator enters the password again: **Sign in**
on the card, or **Settings > Devices & services**. **Sign out Home Assistant** frees the
account before you use the phone. To use both at once, [share the lock](#sharing-the-lock)
with a second account for the phone.

Like the app, Home Assistant uses the password once and saves only the session,
which it renews by itself. A session not renewed for 30 days ends.

## Sharing the lock

Another person, or your own phone, can use the lock in the EasyKey app with a second
EasyKey account. Each account has its own session, so Home Assistant stays signed in to
the first.

1. The person signs up in the EasyKey app with their own email.
2. Someone with [permission](#permissions) opens **Sharing** on the card's **Lock** tab and
   invites that email.
3. The person accepts in the EasyKey app.

The section also shows the lock's owner and whether Home Assistant's account is the owner
or a guest. Only the owner's account can share the lock.

- Access has no time limit. Remove the person to end it.
- If Home Assistant uses a guest's account, **Leave shared lock** gives up that access.
  The entities are then unavailable until the owner invites the account again.
- The EasyKey app shows people you share with the lock's history, including who opened the
  door and when, and offers them temporary PINs. Invite only those you would give a key.
- **Official app notifications** is separate for each account. Home Assistant only shows and
  changes it for its own account; the others use **Push setting** in the EasyKey app.
- The EasyKey app itself does not offer this for Wi-Fi locks, so a change at EasyKey may
  stop it working.
