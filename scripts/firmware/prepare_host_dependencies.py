#!/usr/bin/env python3
"""Materialize the locked component sources exercised by host checks.

Separate from read-only checks. Uses IDF Component Manager 3.0.3, as in IDF 6.0.1.
"""

from pathlib import Path

from idf_component_tools.hash_tools.validate import validate_hash_eq_hashdir
from idf_component_tools.lock.manager import LockManager
from idf_component_tools.sources.fetcher import ComponentFetcher

ROOT = Path(__file__).resolve().parents[2]


def main():
    solution = LockManager(ROOT / 'firmware/dependencies.lock').load()
    destination = ROOT / 'firmware/managed_components'
    # Product Settings is implemented by ``firmware/components/espocket_settings``.
    # It intentionally has no registry entry in dependencies.lock, so it must not
    # be looked up or downloaded as a host dependency.  Keep this list limited to
    # registry components that are actually locked; the product component is
    # exercised by the host tests from the checkout itself.
    names = (
        'espressif/esp-boost', 'lvgl/lvgl',
        'espressif/brookesia_app_store', 'espressif/brookesia_system_core',
        'espressif/brookesia_gui_interface', 'espressif/brookesia_gui_lvgl',
        'espressif/brookesia_hal_adaptor', 'espressif/brookesia_lib_utils',
        'espressif/brookesia_hal_boards',
        'espressif/brookesia_service_display', 'espressif/brookesia_service_http',
        'espressif/brookesia_service_storage', 'espressif/esp_board_manager',
        'espressif/esp_lv_decoder', 'espressif/brookesia_agent_manager',
        'espressif/brookesia_agent_xiaozhi', 'espressif/brookesia_emulation_nes',
        'espressif/brookesia_hal_interface', 'espressif/brookesia_mcp_utils',
        'espressif/brookesia_runtime_js', 'espressif/brookesia_runtime_manager',
        'espressif/brookesia_service_audio', 'espressif/brookesia_service_helper',
        'espressif/brookesia_service_manager', 'espressif/brookesia_service_wifi',
        'espressif/esp_xiaozhi', 'espressif/mcp-c-sdk',
    )
    for name in names:
        component = next(item for item in solution.dependencies if item.name == name)
        existing = destination / name.replace('/', '__')
        if not existing.exists():
            destination.mkdir(parents=True, exist_ok=True)
            if not ComponentFetcher(component, destination).download():
                raise RuntimeError(f'{name} dependency was not materialized')
        validate_hash_eq_hashdir(str(existing), component.component_hash)
        print(f'Host dependency ready: {component.name} {component.version}')



if __name__ == '__main__':
    main()
