"""Keep the dashboard card in step with the integration's sensors and models."""

import re
from xml.etree import ElementTree

from custom_components.ha_ninebot_x3.binary_sensor import FLAGS
from custom_components.ha_ninebot_x3.card import FOLDER
from custom_components.ha_ninebot_x3.const import DOMAIN
from custom_components.ha_ninebot_x3.profiles import MODELS
from custom_components.ha_ninebot_x3.sensor import MAIN, descriptions_for

SOURCE = (FOLDER / "ninebot-x3-card.js").read_text()


def test_card_uses_existing_sensors():
    assert f'const PLATFORM = "{DOMAIN}"' in SOURCE
    known = {d.key for d in MAIN} | set(FLAGS)
    listed = re.search(r"const VALUES = {(.*?)};", SOURCE, re.S)[1]
    assert set(re.findall(r"^  (\w+):", listed, re.M)) <= known
    used = re.findall(r"(?:state|show|measure|entities)[(.]\"?((?:vcu|bms1|temp|cell)_\w+)", SOURCE)
    assert used and set(used) <= known
    # The ZT3 Pro provides everything shown on its picture.
    zt3 = {d.key for d in descriptions_for(MODELS["zt3_pro"])}
    assert {"bms1_rbmssoc", "temp_max", "vcu_rbodytemp", "vcu_rspeed"} <= zt3


def test_drawings_match_models():
    listed = re.search(r"const DRAWINGS = {(.*?)};", SOURCE, re.S)[1]
    drawings = dict(re.findall(r'"([^"]+)": "([^"]+)"', listed))
    assert set(drawings) <= {m.label for m in MODELS.values()}
    boxes = {
        ElementTree.parse(FOLDER / name).getroot().get("viewBox")
        for name in (*drawings.values(), "generic.svg")
    }
    assert boxes == {"90 0 980 1000"}
