"""Tests for what HACS and Home Assistant expect to find in the repository."""

import json
from pathlib import Path
import struct

import yaml

from custom_components.candy_hoover.binary_sensor import TANK_WARNINGS
from custom_components.candy_hoover.button import BUTTONS, START
from custom_components.candy_hoover.config_flow import PROGRAM_SCHEMA
from custom_components.candy_hoover.known_programs import KNOWN_MODELS
from custom_components.candy_hoover.number import NUMBERS
from custom_components.candy_hoover.select import PROGRAM, SOIL_LEVEL, SOIL_LEVELS
from custom_components.candy_hoover.sensor import (
    CYCLES,
    PROGRAM_DURATION,
    PROGRAM_NAME,
    SENSORS,
)
from custom_components.candy_hoover.switch import SWITCHES

ROOT = Path(__file__).parents[1]
INTEGRATION = ROOT / "custom_components" / "candy_hoover"


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def leaves(node, prefix=""):
    if isinstance(node, dict):
        return {
            leaf
            for key, value in node.items()
            for leaf in leaves(value, f"{prefix}{key}.")
        }
    return {prefix.rstrip(".")}


def test_translations_have_the_same_keys():
    assert leaves(load(INTEGRATION / "translations" / "pt.json")) == leaves(
        load(INTEGRATION / "translations" / "en.json")
    )


def test_service_fields_are_translated():
    fields = yaml.safe_load((INTEGRATION / "services.yaml").read_text())[
        "start_program"
    ]["fields"]
    translated = load(INTEGRATION / "translations" / "en.json")["services"][
        "start_program"
    ]["fields"]
    assert set(translated) == set(fields)


def test_enum_sensor_states_are_translated():
    labels = load(INTEGRATION / "translations" / "en.json")["entity"]["sensor"]
    for descriptions in SENSORS.values():
        for description in descriptions:
            if description.options is not None:
                assert set(labels[description.translation_key]["state"]) == set(
                    description.options
                )


def test_sensor_names_are_translated():
    for language in ("en", "pt"):
        names = load(INTEGRATION / "translations" / f"{language}.json")["entity"]["sensor"]
        icons = load(INTEGRATION / "icons.json")["entity"]["sensor"]
        for descriptions in SENSORS.values():
            for description in descriptions:
                key = description.translation_key
                if key is None:
                    assert description.device_class is not None, description.key
                    continue
                assert names[key]["name"], (language, key)
                assert icons[key]["default"].startswith("mdi:"), key


def test_control_names_are_translated():
    controls = [
        ("select", PROGRAM),
        ("select", SOIL_LEVEL),
        ("button", START),
        ("sensor", CYCLES),
        ("sensor", PROGRAM_DURATION),
        ("sensor", PROGRAM_NAME),
        *(("number", description) for description in NUMBERS),
        *(("switch", description) for description in SWITCHES),
        *(("binary_sensor", description) for description in TANK_WARNINGS),
        *(("button", d) for descriptions in BUTTONS.values() for d in descriptions),
    ]
    icons = load(INTEGRATION / "icons.json")["entity"]
    for language in ("en", "pt"):
        names = load(INTEGRATION / "translations" / f"{language}.json")["entity"]
        for platform, description in controls:
            key = description.translation_key
            if key is None:
                assert description.device_class is not None, description.key
                continue
            assert names[platform][key]["name"], (language, platform, key)
            assert icons[platform][key]["default"].startswith("mdi:"), (platform, key)


def test_what_the_program_selector_says_of_a_program_is_translated():
    for language in ("en", "pt"):
        attributes = load(INTEGRATION / "translations" / f"{language}.json")["entity"][
            "select"
        ]["program"]["state_attributes"]
        assert set(attributes) == {
            "known_program",
            "known_model",
            "load_capacity",
            "description",
        }
        assert all(attribute["name"] for attribute in attributes.values()), language


def test_every_known_program_is_described():
    keys = {program.key for model in KNOWN_MODELS for program in model.programs}
    for language in ("en", "pt"):
        texts = load(INTEGRATION / "translations" / f"{language}.json")["entity"][
            "select"
        ]["program"]["state_attributes"]["description"]["state"]
        assert set(texts) == keys, language
        for key, text in texts.items():
            assert text.endswith("."), (language, key)
            # The load a program takes belongs to a model, and is told apart.
            assert "kg" not in text, (language, key)


def test_total_minutes_of_the_remaining_time_is_translated():
    for language in ("en", "pt"):
        attributes = load(INTEGRATION / "translations" / f"{language}.json")["entity"][
            "sensor"
        ]["remaining_time"]["state_attributes"]
        assert attributes["total_minutes"]["name"], language


def test_soil_levels_are_translated():
    for language in ("en", "pt"):
        texts = load(INTEGRATION / "translations" / f"{language}.json")
        states = texts["entity"]["select"]["soil_level"]["state"]
        assert set(states) == set(SOIL_LEVELS), language
        assert all(states.values()), language


def test_start_warnings_are_translated():
    for language in ("en", "pt"):
        texts = load(INTEGRATION / "translations" / f"{language}.json")["exceptions"]
        for key in ("detergent_tank_empty", "softener_tank_empty", "tanks_empty"):
            assert texts[key]["message"], (language, key)


def test_options_flow_texts_are_translated():
    fields = {str(key) for key in PROGRAM_SCHEMA.schema}
    for language in ("en", "pt"):
        options = load(INTEGRATION / "translations" / f"{language}.json")["options"]
        steps = options["step"]
        assert set(steps["init"]["menu_options"]) == {
            "add_program",
            "add_known_programs",
            "edit_program",
            "remove_program",
        }
        assert set(steps["add_known_programs"]["data"]) == {"model"}
        assert steps["add_known_programs"]["description"], language
        of_model = steps["add_known_programs_of_model"]
        assert set(of_model["data"]) == {"programs"}
        assert "{model}" in of_model["description"], language
        for step in ("add_program", "edit_program_details"):
            assert set(steps[step]["data"]) == fields, (language, step)
            assert set(steps[step]["data_description"]) == fields, (language, step)
        assert set(steps["edit_program"]["data"]) == {"selected"}
        assert set(steps["remove_program"]["data"]) == {"programs"}
        assert set(options["error"]) == {
            "name_exists",
            "name_required",
            "spin_speed_step",
        }
        assert all(step["title"] for step in steps.values()), language


def test_known_program_names_are_english_by_default_and_translated():
    def names(language):
        texts = load(INTEGRATION / "translations" / f"{language}.json")
        return texts["selector"]["known_program"]["options"]

    # A program that several models have goes by one name in all of them.
    english = {}
    for model in KNOWN_MODELS:
        for program in model.programs:
            assert english.setdefault(program.key, program.name) == program.name
    assert names("en") == english
    assert set(names("pt")) == set(names("en"))
    assert all(names("pt").values())


def test_manifest_meets_hacs_requirements():
    manifest = load(INTEGRATION / "manifest.json")
    assert {
        "domain",
        "documentation",
        "issue_tracker",
        "codeowners",
        "name",
        "version",
    } <= manifest.keys()
    assert (manifest["domain"], manifest["version"], manifest["requirements"]) == (
        "candy_hoover",
        "0.10.0",
        [],
    )


def test_manifest_declares_the_appliances_category():
    manifest = load(INTEGRATION / "manifest.json")
    assert manifest["categories"] == ["appliances_cleaning"]


def test_manifest_has_the_integration_name():
    manifest = load(INTEGRATION / "manifest.json")
    assert manifest["name"] == "Candy and Hoover Appliances"


def test_hacs_json():
    assert load(ROOT / "hacs.json") == {
        "name": "Candy and Hoover Appliances",
        "homeassistant": "2026.9.0",
    }


def test_brand_icon_is_a_256_pixel_png():
    data = (INTEGRATION / "brand" / "icon.png").read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", data[16:24]) == (256, 256)


def test_license_is_gpl_3():
    text = (ROOT / "LICENSE").read_text()
    assert "GNU GENERAL PUBLIC LICENSE" in text and "Version 3, 29 June 2007" in text


def test_only_one_integration_directory():
    assert [
        p.name
        for p in (ROOT / "custom_components").iterdir()
        if p.is_dir() and p.name != "__pycache__"
    ] == ["candy_hoover"]


def test_no_strings_json():
    assert not (INTEGRATION / "strings.json").exists()


def test_readme_gives_the_address_of_the_card_of_this_release():
    version = load(INTEGRATION / "manifest.json")["version"]
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"/candy_hoover/card/{version}/ha-candy-hoover-card.js" in readme
