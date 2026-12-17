"""Stage the same patched inputs for product assembly and the JSONL simulator."""
import shutil

from prepare_patched_component import inventory, prepare

COMPONENTS = (
    'quickjs-ng', 'esp-boost', 'brookesia_lib_utils', 'brookesia_service_manager',
    'brookesia_service_helper', 'brookesia_runtime_manager', 'brookesia_runtime_js',
    'brookesia_gui_interface', 'brookesia_gui_lvgl', 'brookesia_hal_interface',
    'brookesia_hal_adaptor', 'brookesia_system_core', 'brookesia_service_storage',
    'brookesia_service_display', 'brookesia_service_device', 'brookesia_service_audio',
    'brookesia_emulation_nes', 'brookesia_app_store', 'brookesia_mcp_utils',
    'brookesia_agent_manager', 'brookesia_agent_coze', 'brookesia_agent_xiaozhi',
    'mcp-c-sdk', 'esp_mmap_assets',
)


def prepare_inputs(root, pristine, inputs, patches, guard_disk=None):
    raw_identity = {}
    names = [(name, 'espressif__'+name) for name in COMPONENTS] + [('lvgl__lvgl', 'lvgl__lvgl')]
    for short, name in names:
        source = pristine/name
        if not source.is_dir():
            raise FileNotFoundError(source)
        raw_identity[name] = inventory(source)
        manifests = list((root/'firmware/patches'/name).glob('*/manifest.json'))
        if manifests:
            if len(manifests) != 1:
                raise ValueError(f'Ambiguous patch manifests: {name}')
            shutil.copytree(manifests[0].parent, patches/short)
            prepare(source, patches/short/'manifest.json', inputs/short)
        else:
            shutil.copytree(source, inputs/short)
        if guard_disk:
            guard_disk()
    return raw_identity


def prepare_overlay(build, crypto):
    overlay = build / 'crypto-overlay/mbedtls'
    overlay.mkdir(parents=True)
    (overlay.parent / 'sdkconfig.h').write_text('#pragma once\n')
    for header in (crypto / 'tf-psa-crypto/drivers/builtin/include/mbedtls/private').glob('*.h'):
        (overlay / header.name).symlink_to(header)
    return overlay
