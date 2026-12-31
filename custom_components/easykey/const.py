"""Constants for EasyKey."""

from datetime import timedelta

DOMAIN = "easykey"
TITLE = "EasyKey"

CONF_AGENT_TOKEN = "agent_token"
CONF_COUNTRY = "country"

STATUS_INTERVAL = timedelta(seconds=60)
DETAIL_INTERVAL = timedelta(minutes=10)
FIRMWARE_INTERVAL = timedelta(hours=6)

CONF_SESSION = "session"

WIFI_LOCK = 9
ONLINE = 2
UNLOCKED = 1

OTHER_EVENT = "other"
EVENTS = {
    3: "locked",
    4: "unlocked",
    7: "deadlock_on",
    8: "deadlock_off",
    9: "away_mode_on",
    10: "away_mode_off",
    11: "security_mode_off",
    12: "security_mode_on",
    13: "key_deleted",
    14: "key_added",
    15: "auto_lock_off",
    16: "auto_lock_on",
    17: "factory_reset",
    18: "admin_code_changed",
    19: "power_save_off",
    20: "power_save_on",
    21: "voice_changed",
    22: "language_changed",
    23: "doorbell",
    24: "key_changed",
    25: "infrared_off",
    26: "infrared_on",
    27: "admin_mode_off",
    28: "admin_mode_on",
    32: "vibration_off",
    33: "vibration_on",
    34: "energy_save_off",
    35: "energy_save_on",
    129: "low_battery",
    130: "lockout",
    131: "tamper",
    132: "away_mode_alarm",
    133: "duress",
    134: "mechanical_key",
    135: "malfunction",
    136: "wrong_code",
    137: "vibration",
    138: "low_battery",
}

CONF_ALERTS = "alerts"
CONF_PHONES = "phones"
# Per user and lock: the alerts that the phones of this user do not get.
CONF_MUTED = "muted"
CONF_DIRECTION_TIMEOUTS = "direction_timeouts"
# In seconds.
DIRECTION_TIMEOUT = 30
CONF_ADMIN_ONLY = "admin_only"
CONF_PIN_USERS = "pin_users"
CONF_MANAGE_USERS = "manage_users"
UNLOCKED_MINUTES = "alert_unlocked_minutes"
BATTERY_LEVEL = "alert_battery_level"
# Keys that "Someone came in" is not sent for, such as "pin_3", so that new keys count.
CAME_IN_IGNORED = "came_in_ignored"
# Stands for every way in without a key of its own, such as a temporary PIN.
ANYONE_ELSE = "other"
# Stands for the keys added from now on, which are then left out one by one.
NEW_KEYS = "new"
PERSONAL_KEYS = ("fingerprint", "card", "pin")
QUIET_HOURS = "quiet_hours"
QUIET_START = "alert_quiet_start"
QUIET_END = "alert_quiet_end"
ALARMS_RING = "alarms_ring"
# These may still make a sound in quiet hours.
ALARMS = {
    "tamper",
    "away_mode_alarm",
    "duress",
    "mechanical_key",
    "lockout",
    "wrong_code",
    "vibration",
    "malfunction",
}
# The Wi-Fi part of these locks is made by Wistron NeWeb; keep in step with the manifest.
LOCK_MAC_PREFIX = "64ff0a"
# How often to look for locks added to the account.
LOCKS_INTERVAL = timedelta(hours=1)
# The cloud can lose sight of a lock for a moment.
OFFLINE_DELAY = timedelta(minutes=3)
# The first group is on until the user turns it off. Most are names of events.
# The switch that brings all alerts and their entities to life.
HA_ALERTS = "ha_alerts"
ALERTS = (
    "left_unlocked",
    "offline",
    "battery",
    "signed_out",
    "tamper",
    "away_mode_alarm",
    "duress",
    "mechanical_key",
    "lockout",
    "wrong_code",
    "vibration",
    "malfunction",
    "admin_mode_on",
    "admin_code_changed",
    "key_added",
    "factory_reset",
    "came_in",
    "went_out",
    "doorbell",
    "key_changed",
    "key_deleted",
    "auto_lock_off",
    "infrared_off",
    "vibration_off",
)

KEY_EVENTS = {"unlocked", "key_added", "key_changed", "key_deleted"}
LOG_PAGE = 20
# Looking back for the last use of each key: gently, and not forever.
LOOK_BACK_PER_POLL = 5
LOOK_BACK_PAGES = 50

KEY_TYPES = {"pin": 0, "card": 3, "fingerprint": 4, "face": 7}
# Numbers the lock keeps for itself; keep in step with the card.
SPECIAL_PINS = {250: "Temporary PIN", 252: "One-time PIN", 254: "Administrator PIN"}
ALL_KEYS = 255

# Older log entries, such as those made while signed out, are not fired as events.
EVENT_MAX_AGE = timedelta(minutes=10)

# Kinds of messages in the app's inbox, named like the events where both exist.
MESSAGES = {
    "10010": "firmware",
    "40081": "low_battery",
    "40082": "lockout",
    "40083": "tamper",
    "40084": "away_mode_alarm",
    "40085": "duress",
    "40086": "mechanical_key",
    "40087": "malfunction",
    "40088": "duress",
    "40089": "vibration",
    "4008A": "low_battery",
    "60010": "doorbell",
    "80010": "sharing",
    "80011": "unlocked",
    "80012": "sharing",
    "80013": "sharing",
    "80014": "sharing",
    "80015": "sharing",
    "80016": "unlocked",
    "80017": "sharing",
    "80018": "sharing",
    "80050": "unlocked",
    "80052": "unlocked",
    "80053": "unlocked",
    "80054": "unlocked",
    "80057": "unlocked",
    "80060": "unlocked",
    "80061": "unlocked",
    "80062": "unlocked",
    "80063": "unlocked",
    "80064": "unlocked",
    "80065": "unlocked",
    "80066": "unlocked",
    "80067": "unlocked",
    "80068": "unlocked",
    "90020": "signed_in",
}

METHODS = {
    0: "pin",
    2: "manual",
    3: "card",
    4: "fingerprint",
    7: "face",
    10: "handle",
    11: "inside_button",
    12: "temporary_pin",
    100: "manual",
    103: "app",
    104: "one_touch",
    105: "remote",
}

# The lock does not see people, only how it was opened. Any other way is from outside.
INSIDE_METHODS = {"inside_button", "handle", "manual"}

LANGUAGES = {
    "ar": "Arabic",
    "de": "German",
    "en": "English",
    "es": "Spanish",
    "fr": "French",
    "id": "Indonesian",
    "it": "Italian",
    "ja": "Japanese",
    "ko": "Korean",
    "pl": "Polish",
    "pt": "Portuguese",
    "ru": "Russian",
    "th": "Thai",
    "tr": "Turkish",
    "vi": "Vietnamese",
    "zh": "Chinese",
}

# The cloud only passes the request on; the lock reports its new version later.
INSTALL_TIMEOUT = timedelta(minutes=30)
INSTALL_MIN_BATTERY = 30

# As the app numbers them.
SHARE_STATUSES = {0: "waiting", 1: "accepted", 2: "expired", 3: "left"}
