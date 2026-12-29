"""Optional Home Assistant Core integration test. No server, account or real household."""

import asyncio
import json
import logging
import secrets
import shutil
import tempfile
from datetime import timedelta
from pathlib import Path
from types import MappingProxyType

from homeassistant import bootstrap, config_entries, core, loader, runner
from homeassistant.components import persistent_notification, webhook
from homeassistant.setup import async_setup_component
from homeassistant.util import dt
from hass_nabucasa import remote
import yaml

APP = Path(__file__).resolve().parents[1] / "talerhoernchen"
BLUEPRINT = "talerhoernchen/kuendigung.yaml"


async def setup(hass, folder, key):
    dest = Path(folder) / "blueprints/automation" / BLUEPRINT
    dest.parent.mkdir(parents=True)
    shutil.copyfile(APP / "static/blueprints/kuendigung.yaml", dest)
    config = {
        "homeassistant": dict(time_zone="Europe/Berlin", country="DE", unit_system="metric",
                              currency="EUR", latitude=52.5, longitude=13.4, elevation=50),
        "http": {"server_host": ["127.0.0.1"]},
    }
    loader.async_setup(hass)
    hass.config.skip_pip = True
    hass.config_entries = config_entries.ConfigEntries(hass, config)
    await loader.async_get_custom_components(hass)
    assert await bootstrap.async_load_base_functionality(hass)
    for domain in ("homeassistant", "persistent_notification"):
        assert await async_setup_component(hass, domain, config)
    await bootstrap.async_process_ha_core_config(hass, config["homeassistant"])
    for domain in ("webhook", "calendar"):
        assert await async_setup_component(hass, domain, config)
    hass.state = core.CoreState.running
    await hass.config_entries.async_add(config_entries.ConfigEntry(
        domain="local_calendar", version=1, minor_version=1, data={"calendar_name": "Privat"},
        title="Privat", options={}, source="user", unique_id=None, subentries_data=[],
        discovery_keys=MappingProxyType({})))
    await hass.async_block_till_done()
    entity, = hass.states.async_entity_ids("calendar")
    config["automation"] = [dict(alias="Budget", id="budget", use_blueprint={
        "path": BLUEPRINT, "input": {"calendar": entity, "webhook_id": key}})]
    assert await async_setup_component(hass, "automation", config)
    await hass.async_block_till_done()
    assert hass.states.is_state("automation.budget", "on")
    return entity


async def check(hass, entity, key):
    today = dt.now().date()
    deadline = (today + timedelta(days=14)).isoformat()
    reminder = today.isoformat()
    payload = dict(version=1, kind="deadline", provider="Hörnchen", reference="123456abcdef",
                   deadline=deadline, reminder=reminder)

    async def send(body, address="172.30.33.4", method="POST", webhook_id=key):
        request = webhook.MockRequest(content=json.dumps(body).encode(), mock_source="test", method=method,
                                      headers={"Content-Type": "application/json"}, remote=address)
        response = await webhook.async_handle_webhook(hass, webhook_id, request)
        await hass.async_block_till_done()
        return response.status

    async def events():
        result = await hass.services.async_call("calendar", "get_events", {
            "entity_id": entity, "start_date_time": f"{today} 00:00:00",
            "end_date_time": f"{today + timedelta(days=15)} 00:00:00",
        }, blocking=True, return_response=True)
        return result[entity]["events"]

    def notification():
        notices = persistent_notification._async_get_or_create_notifications(hass)
        return notices.get("talerhoernchen_kalender", {}).get("title")

    # Synthetic origins only. Cloud remote requests can appear to come from loopback.
    assert await send(payload, address="8.8.8.8") == 200
    hass.config.components.add("cloud")
    token = remote.is_cloud_request.set(True)
    try:
        assert webhook.is_cloud_connection(hass)
        assert await send(payload, address="127.0.0.1") == 200
    finally:
        remote.is_cloud_request.reset(token)
        hass.config.components.remove("cloud")
    assert await send(payload, webhook_id="unknown") == 200
    assert await send(payload, method="PUT") == 405
    assert await send(dict(payload, deadline="2099-02-31")) == 200
    assert await send(dict(payload, provider="")) == 200
    assert not notification() and not await events()

    assert await send(dict(version=1, kind="test")) == 200
    assert notification() == "Talerhörnchen · Verbindung bestätigt" and not await events()
    assert await send(dict(payload, reminder="")) == 200
    assert len(await events()) == 1
    for _ in range(2):
        assert await send(payload) == 200
        assert notification() == "Talerhörnchen · Kalender bestätigt"
        assert [(e["start"], e["summary"]) for e in await events()] == [
            (reminder, "Kündigung prüfen · Hörnchen"), (deadline, "Kündigungsfrist · Hörnchen")]


async def main(folder):
    assert not yaml.safe_load((APP / "config.yaml").read_text()).get("homeassistant_api")
    logging.getLogger("homeassistant.components.webhook").setLevel(logging.ERROR)
    key = "talerhoernchen_" + secrets.token_hex(24)
    hass = core.HomeAssistant(folder)
    try:
        entity = await setup(hass, folder, key)
        await check(hass, entity, key)
    finally:
        await hass.async_stop()
    print("OK: local POST, blocked external/cloud requests, calendar confirmation and duplicate detection")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        asyncio.run(main(folder), loop_factory=runner.create_event_loop)
