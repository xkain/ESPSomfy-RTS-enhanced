"""Constants for the ESPSomfy RTS integration."""

from homeassistant.const import Platform

DOMAIN = "espsomfy_rts_enhanced"
CONF_DEV_CHANNEL = "dev_channel"
CONF_BACKUP_AUTO = "backup_auto"
CONF_BACKUP_DAYS = "backup_days"
CONF_BACKUP_AT = "backup_at"
BACKUP_DAYS = ("sun", "mon", "tue", "wed", "thu", "fri", "sat")
NAME_MAX_BYTES = 20
BACKUP_KEEP = 5
SIGNAL_PANEL = f"{DOMAIN}_panel"
SIGNAL_PANEL_SCENE = f"{DOMAIN}_panel_scene"
MANUFACTURER = "xkain"
API_SHADES = "/shades"
API_GROUPS = "/groups"
API_SHADECOMMAND = "/shadeCommand"
API_GROUPCOMMAND = "/groupCommand"
API_HOMECOMMAND = "/homeCommand"
API_TILTCOMMAND = "/tiltCommand"
API_DISCOVERY = "/discovery"
API_LOGIN = "/login"
API_SETPOSITIONS = "/setPositions"
API_SETSENSOR = "/setSensor"
API_SETMYPOSITION = "/setMyPosition"
API_BACKUP = "/backup"
API_REBOOT = "/reboot"
API_SCHEDULES = "/schedules"
API_ADDSCHEDULE = "/addSchedule"
API_SAVESHADE = "/saveShade"
API_SAVEGROUP = "/saveGroup"
API_ADDGROUP = "/addGroup"
API_DELETEGROUP = "/deleteGroup"
API_NEXTGROUP = "/getNextGroup"
API_DELETESCHEDULE = "/deleteSchedule"
API_SAVESCHEDULE = "/saveSchedule"
API_SCENES = "/scenes"
API_APPLYSCENE = "/applyScene"
# Relay OTA (firmware 3.0.1+): the device no longer downloads anything; the integration reads
# the catalog published on Pages, fetches the image and pushes it to /updateFirmware.
# Language packs: the firmware tag first, then the latest copy on Pages, which no branch has to
# carry (main of the official repository is v2 while v3 is in beta).
FW_PAGES_ROOT = "https://xkain.github.io/ESPSomfy-RTS/"
OTA_CATALOG_URL = f"{FW_PAGES_ROOT}ota/index.json"
FW_RAW_ROOT = "https://raw.githubusercontent.com/xkain/ESPSomfy-RTS/"
FW_RELEASES_URL = "https://github.com/xkain/ESPSomfy-RTS/releases/tag/"
FW_V2_REPO = "xkain/ESPSomfy-RTS"
INSTALL_GUIDE_URL = f"{FW_PAGES_ROOT}guide/v2/installation/guide/"
ISSUE_ORIGIN_FIRMWARE = "origin_firmware"
INSTALLER_URL = f"{FW_PAGES_ROOT}installer/"
MIGRATION_GUIDE_URL = f"{FW_PAGES_ROOT}guide/v3/migration/"
ISSUE_V3_USB = "v3_usb_required"
EVT_SHADESTATE = "shadeState"
EVT_GROUPSTATE = "groupState"
EVT_GROUPADDED = "groupAdded"
EVT_GROUPREMOVED = "groupRemoved"
EVT_LISTENER = "listenerEvent"
# Synthetic: read again from /loginContext on every (re)connection; the firmware never pushes it.
EVT_LOGINCONTEXT = "loginContext"
EVT_SHADECOMMAND = "shadeCommand"
EVT_SHADEADDED = "shadeAdded"
EVT_SHADEREMOVED = "shadeRemoved"
EVT_SCHEDULESTATE = "scheduleState"
EVT_SCHEDULEREMOVED = "scheduleRemoved"
EVT_SCENESTATE = "sceneState"
EVT_SCENEREMOVED = "sceneRemoved"
EVT_SCENEPROGRESS = "sceneProgress"
EVT_CONNECTED = "connected"
EVT_FWSTATUS = "fwStatus"
EVT_UPDPROGRESS = "updateProgress"
EVT_WIFISTRENGTH = "wifiStrength"
EVT_ETHERNET = "ethernet"
EVT_MEMSTATUS = "memStatus"

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.COVER,
    Platform.EVENT,
    Platform.SCENE,
    Platform.SENSOR,
    Platform.SWITCH,
    Platform.UPDATE,
]
