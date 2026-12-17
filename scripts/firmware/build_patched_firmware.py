#!/usr/bin/env python3
"""Build the accepted patch baseline in an isolated firmware project copy."""

import argparse
import hashlib
import os
import json
import re
from pathlib import Path
import shutil
import subprocess
import sys

from prepare_patched_component import digest, inventory, prepare, relative_path
from check_glyphs import check as check_glyphs
from prepare_reliability_fixture import MODES as RELIABILITY_MODES, inject as inject_reliability_fixture

ROOT = Path(__file__).resolve().parents[2]
COMPONENT = 'espressif__brookesia_runtime_js'
VERSION = '0.8.3'
PATCHES = ((COMPONENT, VERSION), ('espressif__brookesia_system_core', '0.8.4'),
           ('espressif__brookesia_gui_interface', '0.8.2'))
PATCH_SETS = {
    'baseline': PATCHES,
    'production': PATCHES + (('espressif__brookesia_emulation_nes', '0.8.2'), ('espressif__brookesia_hal_adaptor', '0.8.4'), ('espressif__brookesia_app_settings', '0.8.3'), ('espressif__brookesia_service_display', '0.8.2'), ('espressif__esp_board_manager', '0.5.15'), ('espressif__brookesia_app_store', '0.8.2'), ('espressif__brookesia_lib_utils', '0.8.2'), ('espressif__brookesia_service_storage', '0.8.3'), ('espressif__brookesia_gui_lvgl', '0.8.5'), ('espressif__esp_lv_decoder', '0.4.3'), ('espressif__esp-boost', '0.6.0'), ('espressif__brookesia_mcp_utils', '0.8.0')),
    'hal-candidate': PATCHES + (('espressif__brookesia_hal_adaptor', '0.8.4'),),
    'audio-candidate': PATCHES + (('espressif__brookesia_hal_adaptor', '0.8.4'), ('espressif__brookesia_app_settings', '0.8.3')),
    'display-candidate': PATCHES + (('espressif__brookesia_hal_adaptor', '0.8.4'), ('espressif__brookesia_app_settings', '0.8.3'), ('espressif__brookesia_service_display', '0.8.2')),
}

PATCH_SETS['production'] += (('espressif__mcp-c-sdk', '2.0.1'),)
PATCH_SETS['production'] += (('espressif__brookesia_agent_manager', '0.8.2'),)
PATCH_SETS['production'] += (('espressif__brookesia_service_audio', '0.8.2'),)
PATCH_SETS['production'] += (('espressif__brookesia_service_manager', '0.8.2'),)
PATCH_SETS['production'] += (('espressif__esp_xiaozhi', '0.1.2'),)
PATCH_SETS['production'] += (('espressif__esp-sr', '2.4.4'),)
PATCH_SETS['production'] += (('lvgl__lvgl', '9.5.0'),)
PATCH_SETS['production'] += (('espressif__brookesia_service_http', '0.8.2'),)
PATCH_SETS['gui-candidate'] = PATCH_SETS['production']
PATCH_SETS['scheduler-candidate'] = PATCH_SETS['gui-candidate']

# Keep the explicit candidate entry for reproducible historical commands.
PATCH_SETS['store-candidate'] = PATCH_SETS['production']


def patches_for(root, patch_set):
    """Return registry patches that still apply after Settings became product-owned."""
    product_settings = (Path(root) / 'firmware/native_apps/settings').is_dir()
    return tuple(
        item for item in PATCH_SETS[patch_set]
        if not (product_settings and item[0] == 'espressif__brookesia_app_settings')
    )


def generate_board_manager_config(firmware):
    """Generate the ignored Board Manager sources in an isolated project.

    ``components/gen_bmgr_codes`` is a tool output and therefore is not kept in
    the checkout.  A clean candidate must materialize it from the pinned board
    definitions before reconfigure; otherwise IDF can silently remove the
    generated component and voice builds fail later when they read the audio
    device configuration.  Use the component's generator directly instead of
    relying on the IDF extension argument parser, which varies across IDF
    releases.
    """
    generated = firmware / 'components/gen_bmgr_codes'
    if generated.exists():
        return
    generator = firmware / 'managed_components/espressif__esp_board_manager/gen_bmgr_config_codes.py'
    board = firmware / 'managed_components/espressif__brookesia_hal_boards/boards/waveshare/esp32_s3_touch_amoled_1_75c'
    if not generator.is_file() or not board.is_dir():
        return
    subprocess.run([
        sys.executable, str(generator), '-b', str(board),
        '--project-dir', str(firmware), '--skip-sdkconfig-check',
    ], check=True, cwd=str(firmware))


AUDIO_OPTIONS = {
    'CONFIG_SPIRAM_XIP_FROM_PSRAM': False,
    'CONFIG_SPIRAM_FETCH_INSTRUCTIONS': False,
    'CONFIG_SPIRAM_RODATA': False,
    'CONFIG_BROOKESIA_SERVICE_HTTP_WORKER_NUM': 2,
    'CONFIG_BROOKESIA_SERVICE_HTTP_MAX_CONCURRENT_REQUESTS': 1,
    'CONFIG_BROOKESIA_HAL_ADAPTOR_ENABLE_AUDIO_DEVICE': True,
    'CONFIG_BROOKESIA_HAL_ADAPTOR_AUDIO_ENABLE_CODEC_PLAYER_IMPL': True,
    'CONFIG_BROOKESIA_HAL_ADAPTOR_AUDIO_ENABLE_CODEC_RECORDER_IMPL': False,
    'CONFIG_BROOKESIA_HAL_ADAPTOR_AUDIO_ENABLE_PROCESSOR_IMPL': True,
    'CONFIG_BROOKESIA_SERVICE_AUDIO_ENABLE_AUTO_REGISTER': True,
    # Match the locked AudioProcessorPlaybackConfig DAC (16 kHz, stereo, 16 bit).
    # Simple-player's defaults otherwise resample to 48 kHz without channel conversion.
    'CONFIG_ESP_AUDIO_SIMPLE_PLAYER_RESAMPLE_EN': True,
    'CONFIG_AUDIO_SIMPLE_PLAYER_RESAMPLE_DEST_RATE': 16000,
    'CONFIG_ESP_AUDIO_SIMPLE_PLAYER_CH_CVT_EN': True,
    'CONFIG_AUDIO_SIMPLE_PLAYER_CH_CVT_DEST': 2,
    'CONFIG_ESP_AUDIO_SIMPLE_PLAYER_BIT_CVT_EN': True,
    'CONFIG_AUDIO_SIMPLE_PLAYER_BIT_CVT_DEST_16BIT': True,
    'CONFIG_AUDIO_SIMPLE_PLAYER_BIT_CVT_DEST_24BIT': False,
    'CONFIG_AUDIO_SIMPLE_PLAYER_BIT_CVT_DEST_32BIT': False,
    'CONFIG_VIDEO_PROCESSOR_ENABLE': False,
    'CONFIG_AUDIO_AFE_ENABLE': False,
    'CONFIG_MEDIA_DUMP_ENABLE': False,
    # 466px Generic output needs two internal buffers; keep them below the measured 80KiB block.
    'CONFIG_BROOKESIA_GUI_LVGL_DISPLAY_SOURCE_BUFFER_HEIGHT': 40,
}

VOICE_OPTIONS = {
    'CONFIG_SR_WN_WN9S_NIHAOXIAOZHI': True,
    'CONFIG_BROOKESIA_HAL_ADAPTOR_AUDIO_ENABLE_CODEC_RECORDER_IMPL': True,
    'CONFIG_BROOKESIA_HAL_ADAPTOR_AUDIO_CODEC_RECORDER_BITS': 16,
    'CONFIG_BROOKESIA_HAL_ADAPTOR_AUDIO_CODEC_RECORDER_CHANNELS': 2,
    'CONFIG_BROOKESIA_HAL_ADAPTOR_AUDIO_CODEC_RECORDER_SAMPLE_RATE': 16000,
    'CONFIG_BROOKESIA_HAL_ADAPTOR_AUDIO_CODEC_RECORDER_MIC_LAYOUT': '"MM"',
    'CONFIG_BROOKESIA_HAL_ADAPTOR_AUDIO_CODEC_RECORDER_GENERAL_GAIN': '"30.0"',
    'CONFIG_BROOKESIA_HAL_ADAPTOR_AUDIO_CODEC_RECORDER_CHANNEL_GAINS': '"{}"',
    'CONFIG_AUDIO_AFE_ENABLE': True,
    'CONFIG_AUDIO_ENCODER_OPUS_SUPPORT': True,
    'CONFIG_AUDIO_DECODER_OPUS_SUPPORT': True,
    'CONFIG_XIAOZHI_AUDIO_TASK_ALLOC_STATIC': False,
    'CONFIG_XIAOZHI_AUDIO_TASK_ALLOC_DYNAMIC': True,
    'CONFIG_XIAOZHI_STACK_IN_PSRAM': True,
    'CONFIG_XIAOZHI_AUDIO_TASK_STACK_SIZE': 8192,
    'CONFIG_ESP_WIFI_STATIC_RX_BUFFER_NUM': 10,
    'CONFIG_ESP_WIFI_STATIC_TX_BUFFER_NUM': 8,
    'CONFIG_ESP_WIFI_TX_BA_WIN': 6,
    'CONFIG_MBEDTLS_INTERNAL_MEM_ALLOC': False,
    'CONFIG_MBEDTLS_EXTERNAL_MEM_ALLOC': True,
    'CONFIG_MBEDTLS_DEFAULT_MEM_ALLOC': False,
    'CONFIG_MBEDTLS_CUSTOM_MEM_ALLOC': False,
}

VOICE_PATCH_SETS = frozenset(('production', 'store-candidate', 'gui-candidate', 'scheduler-candidate'))

STORAGE_OPTIONS = {
    'CONFIG_ESPTOOLPY_FLASHSIZE_16MB': False,
    'CONFIG_ESPTOOLPY_FLASHSIZE_32MB': True,
    'CONFIG_ESPTOOLPY_FLASHSIZE': '"32MB"',
    'CONFIG_PARTITION_TABLE_CUSTOM': True,
    'CONFIG_PARTITION_TABLE_CUSTOM_FILENAME': '"partitions_32m.csv"',
    'CONFIG_PARTITION_TABLE_FILENAME': '"partitions_32m.csv"',
    'CONFIG_BROOKESIA_HAL_ADAPTOR_STORAGE_FILE_SYSTEM_LITTLEFS_FORMAT_IF_MOUNT_FAILED': False,
}

PERFORMANCE_OPTIONS = {
    'CONFIG_FREERTOS_GENERATE_RUN_TIME_STATS': False,
    'CONFIG_BROOKESIA_SERVICE_DISPLAY_ENABLE_WORKER': True,
    'CONFIG_BROOKESIA_SERVICE_DISPLAY_WORKER_PRIORITY': 8,
    'CONFIG_BROOKESIA_SERVICE_DISPLAY_WORKER_STACK_SIZE': 8192,
    'CONFIG_BROOKESIA_SERVICE_DISPLAY_WORKER_STACK_IN_EXT': True,
    'CONFIG_BROOKESIA_SYSTEM_CORE_WORKER_POLL_INTERVAL_MS': 10,
    # Three 94 KiB System workers must use PSRAM; keeping these stacks in the
    # internal heap exhausts pthread task resources during display startup.
    'CONFIG_BROOKESIA_SYSTEM_CORE_WORKER_STACK_IN_EXT': True,
    'CONFIG_BROOKESIA_SERVICE_DISPLAY_WORKER_POLL_INTERVAL_MS': 5,
    'CONFIG_BROOKESIA_SERVICE_DISPLAY_WORKER_0_CORE_ID': 0,
    'CONFIG_BROOKESIA_SERVICE_DISPLAY_WORKER_1_CORE_ID': 0,
    # The product Audio Owner runs both I2S directions at 16 kHz.
    'CONFIG_BROOKESIA_EMULATION_NES_AUDIO_SAMPLE_RATE': 16000,
    'CONFIG_BROOKESIA_EMULATION_NES_CPU_IN_IRAM': True,
    'CONFIG_BROOKESIA_EMULATION_NES_ENABLE_WORKER': True,
    # Lower priorities empirically starve NES under background services.
    'CONFIG_BROOKESIA_EMULATION_NES_WORKER_PRIORITY': 7,
    'CONFIG_BROOKESIA_EMULATION_NES_WORKER_STACK_SIZE': 8192,
    'CONFIG_BROOKESIA_EMULATION_NES_WORKER_STACK_IN_EXT': True,
    'CONFIG_BROOKESIA_EMULATION_NES_WORKER_POLL_INTERVAL_MS': 1,
    'CONFIG_BROOKESIA_EMULATION_NES_WORKER_0_CORE_ID': 1,
    'CONFIG_BROOKESIA_EMULATION_NES_WORKER_1_CORE_ID': 1,
    'CONFIG_LV_USE_RLE': True,
    'CONFIG_LV_BIN_DECODER_RAM_LOAD': False,
    'CONFIG_COMPILER_OPTIMIZATION_DEBUG': False,
    'CONFIG_COMPILER_OPTIMIZATION_SIZE': False,
    'CONFIG_COMPILER_OPTIMIZATION_PERF': True,
    'CONFIG_COMPILER_OPTIMIZATION_NONE': False,
    'CONFIG_LV_FONT_MONTSERRAT_10': True,
    'CONFIG_LV_FONT_MONTSERRAT_12': True,
    'CONFIG_LV_FONT_MONTSERRAT_14': True,
    'CONFIG_LV_FONT_MONTSERRAT_16': True,
}

DISPLAY_TRANSFER_BYTES = 466 * 32 * 2


def configure_display_transfer(text):
    pattern = re.compile(r'(static periph_spi_config_t esp_bmgr_spi_display_cfg = \{.*?\.max_transfer_sz = )(\d+)(,.*?\n\};)', re.DOTALL)
    matched = pattern.search(text)
    if not matched or int(matched[2]) not in (9320, DISPLAY_TRANSFER_BYTES):
        raise ValueError('Unexpected generated display SPI configuration')
    return text[:matched.start()] + matched[1] + str(DISPLAY_TRANSFER_BYTES) + matched[3] + text[matched.end():]


def configure_voice_input(text):
    pattern = re.compile(r'const static dev_audio_codec_config_t esp_bmgr_audio_adc_cfg = \{.*?\n\};', re.DOTALL)
    matched = pattern.search(text)
    if not matched:
        raise ValueError('Unexpected generated audio ADC configuration')
    original = matched[0]
    values = {
        'chip': ('"es7210"', '"es7210"'),
        'adc_enabled': ('true', 'true'),
        'adc_max_channel': ('2', '2'),
        'adc_channel_mask': ('0x7', '0x3'),
        'adc_channel_labels': ('"NA,RE,FR,FL"', '"FL,FR"'),
        'adc_init_gain': ('0', '30'),
    }
    configured = original
    for name, (previous, expected) in values.items():
        field = re.compile(r'(\.' + name + r' = )([^\n]+)(,\n)')
        selected = field.search(configured)
        if not selected or selected[2] not in (previous, expected):
            raise ValueError(f'Unexpected generated audio ADC configuration: {name}')
        configured = field.sub(lambda selection: selection[1] + expected + selection[3], configured, count=1)
    return text[:matched.start()] + configured + text[matched.end():]


HID_OPTIONS = {
    # S3 IRAM and internal data RAM share a budget. Keep Wi-Fi routines in Flash
    # so the BLE controller can allocate its internal/DMA heap alongside Wi-Fi.
    'CONFIG_ESP_WIFI_IRAM_OPT': False,
    'CONFIG_ESP_WIFI_RX_IRAM_OPT': False,
    'CONFIG_BROOKESIA_HAL_ADAPTOR_ENABLE_BLE_DEVICE': True,
    'CONFIG_BT_ENABLED': True,
    'CONFIG_BT_NIMBLE_ENABLED': True,
    'CONFIG_BT_CONTROLLER_ENABLED': True,
    'CONFIG_BT_NIMBLE_ROLE_PERIPHERAL': True,
    'CONFIG_BT_NIMBLE_GATT_SERVER': True,
    'CONFIG_BT_NIMBLE_ROLE_CENTRAL': False,
    'CONFIG_BT_NIMBLE_ROLE_OBSERVER': False,
    'CONFIG_BT_NIMBLE_GATT_CLIENT': False,
    'CONFIG_BT_NIMBLE_SECURITY_ENABLE': True,
    'CONFIG_BT_NIMBLE_SM_SC': True,
    'CONFIG_BT_NIMBLE_NVS_PERSIST': True,
    'CONFIG_BT_NIMBLE_HANDLE_REPEAT_PAIRING_DELETION': False,
    'CONFIG_BT_NIMBLE_MEM_ALLOC_MODE_EXTERNAL': True,
    'CONFIG_BT_NIMBLE_MAX_CONNECTIONS': '1',
}


def configure_hid(text):
    lines = [line for line in text.splitlines()
             if not any(line.startswith(key + '=') or line == '# ' + key + ' is not set'
                        for key in HID_OPTIONS)]
    for key, value in HID_OPTIONS.items():
        lines.append(key + '=y' if value is True else '# ' + key + ' is not set' if value is False else key + '=' + value)
    return '\n'.join(lines) + '\n'


def verify_hid_config(text):
    for key, value in HID_OPTIONS.items():
        expected = key + '=y' if value is True else '# ' + key + ' is not set' if value is False else key + '=' + value
        # Kconfig omits disabled symbols whose dependencies are hidden.
        if value is False:
            if key + '=y' in text.splitlines():
                raise ValueError(f'Unsafe HID configuration: {key}')
        elif expected not in text.splitlines():
            raise ValueError(f'Incomplete HID configuration: {key}')


def _performance_option_line(key, value):
    if value is True:
        return key + '=y'
    if value is False:
        return '# ' + key + ' is not set'
    return f'{key}={value}'


def configure_performance(text):
    lines = [line for line in text.splitlines()
             if not any(line.startswith(key + '=') or line == '# ' + key + ' is not set'
                        for key in PERFORMANCE_OPTIONS)]
    for key, enabled in PERFORMANCE_OPTIONS.items():
        lines.append(_performance_option_line(key, enabled))
    return '\n'.join(lines) + '\n'


def verify_performance_config(text):
    for key, enabled in PERFORMANCE_OPTIONS.items():
        expected = _performance_option_line(key, enabled)
        if expected not in text.splitlines():
            raise ValueError(f'Incomplete product performance configuration: {key}')


def configure_storage(text):
    lines = [line for line in text.splitlines()
             if not any(line.startswith(key + '=') or line == '# ' + key + ' is not set'
                        for key in STORAGE_OPTIONS)]
    for key, value in STORAGE_OPTIONS.items():
        lines.append(key + '=y' if value is True else '# ' + key + ' is not set' if value is False else key + '=' + value)
    return '\n'.join(lines) + '\n'


def verify_storage_config(text):
    for key, value in STORAGE_OPTIONS.items():
        expected = key + '=y' if value is True else '# ' + key + ' is not set' if value is False else key + '=' + value
        if expected not in text.splitlines():
            raise ValueError(f'Unsafe or incomplete storage configuration: {key}')


def audio_dependencies(root):
    path = root / 'firmware/patches/espressif__brookesia_hal_adaptor/0.8.4/audio-candidate-dependencies.json'
    document = json.loads(path.read_text())
    if document['schema_version'] != 1:
        raise ValueError('Unknown audio candidate dependency schema')
    dependencies = dict(document['dependencies'])
    store_path = root / 'firmware/store-app-dependencies.json'
    if store_path.exists():
        store = json.loads(store_path.read_text())
        if store['schema_version'] != 1 or set(dependencies) & set(store['dependencies']):
            raise ValueError('Invalid Store dependency identities')
        dependencies.update(store['dependencies'])
    return dependencies


def display_options(display_buffer_height, *, voice=False):
    if display_buffer_height not in (40, 80):
        raise ValueError('Unsupported display buffer height')
    return {**AUDIO_OPTIONS, **(VOICE_OPTIONS if voice else {}),
            'CONFIG_BROOKESIA_GUI_LVGL_DISPLAY_SOURCE_BUFFER_HEIGHT': display_buffer_height}


def configure_audio_candidate(text, *, display_buffer_height=40, voice=False):
    options = display_options(display_buffer_height, voice=voice)
    lines = [line for line in text.splitlines() if not any(
        line.startswith(key + '=') or line.startswith('# ' + key + ' ')
        for key in options)]
    for key, enabled in options.items():
        if type(enabled) is bool:
            lines.append(_performance_option_line(key, enabled))
        else:
            lines.append(key + '=' + str(enabled))
    return '\n'.join(lines) + '\n'


def verify_audio_config(text, *, display_buffer_height=40, voice=False):
    options = display_options(display_buffer_height, voice=voice)
    for key, enabled in options.items():
        if type(enabled) is bool:
            valid = (key + '=y' in text.splitlines()) == enabled
        else:
            valid = key + '=' + str(enabled) in text.splitlines()
        if not valid:
            raise ValueError(f'Unsafe or incomplete audio candidate configuration: {key}')


def registry_lock(path):
    entries = {}
    for match in re.finditer(r'^  ([^ \n]+):\n(.*?)(?=^  [^ \n]+:|^\S|\Z)',
                             path.read_text(), re.MULTILINE | re.DOTALL):
        name, body = match.groups()
        version = re.search(r'^    version: (.+)$', body, re.MULTILINE)
        checksum = re.search(r'^    component_hash: (.+)$', body, re.MULTILINE)
        if checksum and version:
            entries[name] = {'version': version[1], 'component_hash': checksum[1]}
    return entries


def merge_locked_dependencies(locked, extra):
    """Accept repeated pinned identities, but never silently replace a version/hash."""
    conflicts = sorted(name for name in locked.keys() & extra.keys()
                       if locked[name] != extra[name])
    if conflicts:
        raise ValueError(f'Conflicting dependency constraints: {conflicts}')
    return {**locked, **extra}


def pin_registry_dependencies(text, locked):
    for name, identity in locked.items():
        # Existing direct dependencies retain their visibility. New constraints only pin versions.
        pattern = re.compile(r'^  ' + re.escape(name) + r': [^\n]+$', re.MULTILINE)
        if pattern.search(text):
            text = pattern.sub(f'  {name}: "{identity["version"]}"', text)
        elif f'  {name}:\n' not in text:
            text += f'  {name}:\n    version: "{identity["version"]}"\n    require: no\n'
    return text


def configure_ci_board(root, diagnostics, *, run=subprocess.run):
    """Bootstrap board defaults with exact pins, then restore verified source inputs.

    IDF may re-solve the lock on the first set-target. Keep original bytes and
    generated evidence separately; a failed bootstrap must never reach staging.
    """
    firmware = Path(root).resolve() / 'firmware'
    manifest = firmware / 'main/idf_component.yml'
    lock = firmware / 'dependencies.lock'
    original_manifest, original_lock = manifest.read_bytes(), lock.read_bytes()
    original = registry_lock(lock)
    constraints = merge_locked_dependencies(original, audio_dependencies(root))
    pinned = pin_registry_dependencies(original_manifest.decode(), constraints).encode()
    diagnostics = Path(diagnostics)
    diagnostics.mkdir(parents=True, exist_ok=True)
    (diagnostics / 'main.original.yml').write_bytes(original_manifest)
    (diagnostics / 'main.bootstrap.yml').write_bytes(pinned)
    (diagnostics / 'dependencies.original.lock').write_bytes(original_lock)
    manifest.write_bytes(pinned)
    board = firmware / 'managed_components/espressif__brookesia_hal_boards/boards/waveshare/esp32_s3_touch_amoled_1_75c'
    commands = [
        ['set-target', 'esp32s3'],
        ['reconfigure'],
        ['gen-bmgr-config', '-b', str(board)],
        ['-D', 'SDKCONFIG_DEFAULTS=sdkconfig.defaults;components/gen_bmgr_codes/board_manager.defaults', 'reconfigure'],
    ]
    required = set(original)
    if (firmware / 'native_apps/settings').is_dir():
        required.discard('espressif/brookesia_app_settings')
    try:
        for command in commands:
            run(['idf.py', '-C', str(firmware), *command], check=True)
            actual = registry_lock(lock)
            changed = {name for name, identity in actual.items()
                       if constraints.get(name) != identity}
            changed.update(required - actual.keys())
            if changed:
                raise ValueError(f'Unexpected bootstrap registry dependency drift: {sorted(changed)}')
            if manifest.read_bytes() != pinned:
                raise ValueError('Bootstrap manifest changed unexpectedly; preserve evidence')
    finally:
        # Preserve even failed resolver output; do not conceal failure by restoring it.
        if lock.is_file():
            (diagnostics / 'dependencies.bootstrap.lock').write_bytes(lock.read_bytes())
    manifest.write_bytes(original_manifest)
    lock.write_bytes(original_lock)


def verify_registry_lock(original, generated, patch_set='production', root=ROOT):
    expected = registry_lock(original)
    actual = registry_lock(generated)
    if patch_set in ('production', 'audio-candidate', 'display-candidate', 'store-candidate', 'gui-candidate', 'scheduler-candidate'):
        extra = audio_dependencies(root)
        expected = merge_locked_dependencies(expected, extra)
    for component, _ in patches_for(root, patch_set):
        expected.pop(component.replace('__', '/'), None)
    if (Path(root) / 'firmware/native_apps/settings').is_dir():
        expected.pop('espressif/brookesia_app_settings', None)
    if actual != expected:
        changed = sorted(name for name in set(actual) | set(expected)
                         if actual.get(name) != expected.get(name))
        raise ValueError(f'Unexpected registry dependency drift: {changed}')


def patch_manifest(root, component, version, patch_set):
    filename = 'scheduler-candidate.json' if patch_set == 'scheduler-candidate' and component == 'espressif__brookesia_system_core' else 'manifest.json'
    return root / 'firmware/patches' / component / version / filename


def stage(root, workspace, sdkconfig, patch_set='production', *, display_buffer_height=40, display_single_buffer=False, reliability_fixture=None, managed_components=None, compose=None):
    for key in ('ESPOCKET_EXTENSION_PROFILE', 'ESPOCKET_EXTENSION_ROOT', 'ESPOCKET_EXTENSION_LOCK'):
        if key in os.environ:
            raise ValueError(f'{key} is not accepted by the standalone firmware build')
    if reliability_fixture:
        if patch_set != 'production' or reliability_fixture not in RELIABILITY_MODES:
            raise ValueError('Reliability fixture requires the production patch set and a known mode')
        conflicting = ('ESPOCKET_PACKAGE_ACCEPTANCE_TEST', 'ESPOCKET_M2_LIFECYCLE_STRESS',
                       'ESPOCKET_M6_RECLAIM_ON_TIMEOUT_TEST', 'ESPOCKET_M8_CARD_SAMPLE_TEST',
                       'ESPOCKET_M8_RECLAIM_NATIVE_TEST', 'ESPOCKET_M8_RECLAIM_RUNTIME_TEST')
        enabled = set(sdkconfig.read_text().splitlines())
        if any('CONFIG_' + flag + '=y' in enabled for flag in conflicting):
            raise ValueError('Reliability fixture conflicts with another automatic test fixture')
    source_spelling = str(root / 'firmware')
    root = root.resolve()
    source = root / 'firmware'
    workspace = workspace.resolve()
    if (source / 'components/shell_circular/.composed_watch_face').exists():
        raise ValueError('Composed watch face files are only allowed in a staged build')
    if workspace.exists():
        raise ValueError('Workspace must be new; preserve previous build evidence')
    if workspace == root or root in workspace.parents or workspace in root.parents:
        raise ValueError('Workspace must be outside the source checkout')
    registry_root = (Path(managed_components).resolve() if managed_components is not None
                     else source / 'managed_components')
    registry_input = None
    if managed_components is not None:
        if registry_root == (source / 'managed_components').resolve():
            raise ValueError('Explicit pristine inputs must be separate from the configured tree')
        if registry_root == workspace or registry_root in workspace.parents or workspace in registry_root.parents:
            raise ValueError('Pristine inputs and build workspace must be separate')
        if not registry_root.is_dir():
            raise ValueError('Pristine managed component input directory is missing')
        registry_input = {'source': str(registry_root), 'source_files': inventory(registry_root)}
    manifests = []
    for component, version in patches_for(root, patch_set):
        registry = registry_root / component
        manifest = patch_manifest(root, component, version, patch_set)
        locked = json.loads(manifest.read_text())
        if locked['component'] != component or locked['upstream_version'] != version:
            raise ValueError('Unexpected patch identity')
        if inventory(registry) != locked['source_files']:
            raise ValueError('Locked source inventory/hash mismatch')
        manifests.append((component, version, registry, manifest, locked))
    workspace.mkdir(parents=True)
    firmware = workspace / 'firmware'
    # Real copies: the component manager may rewrite lockfiles or delete unused caches.
    def ignore_generated(directory, names):
        ignored = {'node_modules', '__pycache__'}
        if Path(directory) == source:
            ignored |= {'build', 'sdkconfig', 'sdkconfig.old', 'littlefs'}
            if managed_components is not None:
                ignored.add('managed_components')
        return set(names) & ignored

    shutil.copytree(source, firmware, ignore=ignore_generated)
    if managed_components is not None:
        shutil.copytree(registry_root, firmware / 'managed_components')
        if inventory(firmware / 'managed_components') != registry_input['source_files']:
            raise ValueError('Pristine managed component input changed while copying')
    generate_board_manager_config(firmware)
    # Preserve the product CMake staging gate in isolated builds and input evidence.
    policy = Path('scripts/firmware/artifact_policy.py')
    if (root / policy).is_file():
        (workspace / policy.parent).mkdir(parents=True)
        shutil.copyfile(root / policy, workspace / policy)
    # Freeze icon generator inputs beside the isolated project.
    icon_support = Path('scripts/firmware/icons')
    if (root / icon_support / 'manifest.json').is_file():
        shutil.copytree(root / icon_support, workspace / icon_support)
    fixture = inject_reliability_fixture(root, firmware, reliability_fixture) if reliability_fixture else None

    # Board Manager emits absolute component paths. Keep the copied board input
    # inside this workspace, rather than selecting a component from the checkout.
    generated_board = firmware / 'components/gen_bmgr_codes'
    audio_devices = generated_board / 'gen_board_device_config.c'
    if audio_devices.is_file() and patch_set in VOICE_PATCH_SETS:
        audio_devices.write_text(configure_voice_input(audio_devices.read_text()))
    display_peripheral = generated_board / 'gen_board_periph_config.c'
    if display_peripheral.is_file() and patch_set == 'production':
        display_peripheral.write_text(configure_display_transfer(display_peripheral.read_text()))
    for name in ('CMakeLists.txt', 'idf_component.yml', 'board_manager.defaults'):
        generated = generated_board / name
        if generated.is_file():
            generated.write_text(generated.read_text().replace(source_spelling, str(firmware)).replace(str(source), str(firmware)))
    board_manifest = generated_board / 'idf_component.yml'
    if board_manifest.is_file():
        for match in re.finditer(r'^\s+override_path: ["\']?(/[^"\'\n]+)',
                                 board_manifest.read_text(), re.MULTILINE):
            selected_board_component = Path(match[1]).resolve()
            if not selected_board_component.is_relative_to(firmware):
                raise ValueError('Generated board override is outside the isolated firmware; regenerate board configuration')
    shutil.copyfile(sdkconfig, firmware / 'sdkconfig')
    main_manifest = firmware / 'main/idf_component.yml'
    constraints = registry_lock(source / 'dependencies.lock')
    if (source / 'native_apps/settings').is_dir():
        constraints.pop('espressif/brookesia_app_settings', None)
    audio_extra = audio_dependencies(root) if patch_set in ('production', 'audio-candidate', 'display-candidate', 'store-candidate', 'gui-candidate', 'scheduler-candidate') else {}
    constraints = merge_locked_dependencies(constraints, audio_extra)
    text = pin_registry_dependencies(main_manifest.read_text(), constraints)
    patch_inputs = []
    for component, version, registry, manifest, locked in manifests:
        patched = prepare(registry, manifest, workspace / 'patched_components' / component)
        dependency = component.replace('__', '/')
        original = f'  {dependency}: "{version}"\n'
        structured = f'  {dependency}:\n    version: "{version}"\n    require: no\n'
        override = (f'  {dependency}:\n'
                    f'    version: "{version}"\n'
                    f'    override_path: "../../patched_components/{component}"\n')
        if text.count(original) == 1:
            text = text.replace(original, override)
        elif text.count(structured) == 1:
            text = text.replace(structured, override + '    require: no\n')
        else:
            raise ValueError(f'Main manifest no longer matches locked patch version: {dependency}')
        patch_inputs.append({'component': component, 'version': version,
                             'manifest_sha256': digest(manifest), 'manifest_file': manifest.name, 'source_files': locked['source_files'],
                             'patched_component': str(patched)})
    main_manifest.write_text(text)
    config = firmware / 'sdkconfig'
    if patch_set == 'production':
        config.write_text(configure_storage(configure_hid(config.read_text())))
    if patch_set in ('production', 'audio-candidate', 'display-candidate', 'store-candidate', 'gui-candidate', 'scheduler-candidate'):
        config.write_text(configure_audio_candidate(config.read_text(), display_buffer_height=display_buffer_height,
                                                   voice=patch_set in VOICE_PATCH_SETS))
        config.write_text(configure_performance(config.read_text()))
    elif display_buffer_height != 40:
        display_options(display_buffer_height)
        lines = [line for line in config.read_text().splitlines()
                 if 'CONFIG_BROOKESIA_GUI_LVGL_DISPLAY_SOURCE_BUFFER_HEIGHT' not in line]
        config.write_text('\n'.join(lines) + f'\nCONFIG_BROOKESIA_GUI_LVGL_DISPLAY_SOURCE_BUFFER_HEIGHT={display_buffer_height}\n')
    if display_single_buffer:
        lines = [line for line in config.read_text().splitlines()
                 if 'CONFIG_BROOKESIA_GUI_LVGL_DISPLAY_SOURCE_REQUIRE_DOUBLE_BUFFER' not in line]
        config.write_text('\n'.join(lines) + '\n# CONFIG_BROOKESIA_GUI_LVGL_DISPLAY_SOURCE_REQUIRE_DOUBLE_BUFFER is not set\n')
    lines = [line for line in config.read_text().splitlines()
             if 'CONFIG_BROOKESIA_RUNTIME_JS_ASYNC_STACK_SIZE' not in line]
    config.write_text('\n'.join(lines) + '\nCONFIG_BROOKESIA_RUNTIME_JS_ASYNC_STACK_SIZE=16384\n')
    extensions = compose(firmware) if compose else {'profile': 'standalone', 'count': 0, 'redistributable': True}
    if not compose and (root / '.git').exists():
        revision = subprocess.run(['git', '-C', str(root), 'rev-parse', 'HEAD'], capture_output=True, text=True, check=False)
        if revision.returncode == 0:
            extensions['core_commit'] = revision.stdout.strip()
            extensions['core_tracked_clean'] = subprocess.run(
                ['git', '-C', str(root), 'diff', '--quiet', 'HEAD', '--', 'firmware', 'scripts/firmware'], check=False
            ).returncode == 0
    (workspace / 'patch-inputs.json').write_text(json.dumps({
        'extensions': extensions,
        'patch_set': patch_set,
        'reliability_fixture': fixture,
        'voice_enabled': patch_set in VOICE_PATCH_SETS,
        'product_display_transfer_bytes': DISPLAY_TRANSFER_BYTES if patch_set == 'production' else None,
        'audio_candidate_dependencies': audio_extra,
        'display_buffer_height': next((int(line.split('=')[1]) for line in config.read_text().splitlines()
                                      if line.startswith('CONFIG_BROOKESIA_GUI_LVGL_DISPLAY_SOURCE_BUFFER_HEIGHT=')), None),
        'display_single_buffer': display_single_buffer,
        'patches': patch_inputs,
        'registry_input': registry_input,
        'sdkconfig_input_sha256': digest(sdkconfig), 'async_stack_bytes': 16384,
        'original_registry_lock_sha256': digest(source / 'dependencies.lock'),
        'firmware_project': str(firmware),
    }, indent=2) + '\n')
    snapshot_inputs(workspace, sdkconfig)
    return firmware


def product_inventory(firmware):
    """Local build inputs; IDF owns generated config, cache and filesystem output."""
    excluded = {'build', 'managed_components', 'sdkconfig', 'sdkconfig.old',
                'dependencies.lock', 'littlefs', 'node_modules', '__pycache__'}
    return {name: value for name, value in inventory_filtered(firmware, excluded).items()}


def inventory_filtered(directory, excluded):
    result = {}
    for base, dirs, files in os.walk(directory, followlinks=False):
        dirs[:] = sorted(name for name in dirs if name not in excluded)
        for name in dirs + files:
            path = Path(base) / name
            if path.is_symlink():
                raise ValueError(f'Symlink not supported: {path}')
        for name in sorted(files):
            if name not in excluded:
                path = Path(base) / name
                result[path.relative_to(directory).as_posix()] = digest(path)
    return result


def snapshot_inputs(workspace, sdkconfig):
    evidence = workspace / 'inputs'
    evidence.mkdir()
    firmware = workspace / 'firmware'
    shutil.copyfile(sdkconfig, evidence / 'sdkconfig.original')
    shutil.copyfile(firmware / 'dependencies.lock', evidence / 'dependencies.original.lock')
    shutil.copyfile(firmware / 'sdkconfig', evidence / 'sdkconfig.prepared')
    shutil.copyfile(workspace / 'patch-inputs.json', evidence / 'patch-inputs.json')
    if (workspace / 'scripts').is_dir():
        shutil.copytree(workspace / 'scripts', evidence / 'build-support/scripts')
    snapshot = {'schema_version': 1, 'status': 'prepared',
                'product_files': product_inventory(firmware),
                'support_files': inventory_filtered(workspace / 'scripts', {'__pycache__'}),
                'patched_files': inventory(workspace / 'patched_components'),
                'evidence_files': inventory(evidence),
                'transformations': ['board paths relocated into isolated workspace',
                                    'patch-set configuration and board audio/display settings',
                                    'registry constraints pinned; maintained patches applied exactly']}
    payload = json.dumps(snapshot, sort_keys=True, separators=(',', ':')).encode()
    snapshot['input_fingerprint'] = hashlib.sha256(payload).hexdigest()
    (workspace / 'input-snapshot.json').write_text(json.dumps(snapshot, indent=2) + '\n')


def verify_inputs(workspace):
    saved = json.loads((workspace / 'input-snapshot.json').read_text())
    fingerprint = saved.pop('input_fingerprint')
    payload = json.dumps(saved, sort_keys=True, separators=(',', ':')).encode()
    if hashlib.sha256(payload).hexdigest() != fingerprint:
        raise ValueError('Input snapshot fingerprint mismatch')
    for key, actual in [('product_files', product_inventory(workspace / 'firmware')),
                        ('support_files', inventory_filtered(workspace / 'scripts', {'__pycache__'})),
                        ('patched_files', inventory(workspace / 'patched_components')),
                        ('evidence_files', inventory(workspace / 'inputs'))]:
        if saved.get(key, {}) != actual:
            raise ValueError(f'Staged immutable input drift: {key}')
    return fingerprint


def verify_selected_components(workspace, patch_set):
    description = json.loads((workspace / 'firmware/build/project_description.json').read_text())
    for component, _ in patches_for(workspace, patch_set):
        selected = Path(description['build_component_info'][component]['dir']).resolve()
        expected = workspace.resolve() / 'patched_components' / component
        if selected != expected:
            raise ValueError(f'Build selected unexpected patched source: {selected}')


def archive_candidate(workspace):
    """Called only after IDF build and config/lock/source verification succeeds."""
    fingerprint = verify_inputs(workspace)
    firmware = workspace / 'firmware'
    build = firmware / 'build'
    candidate = workspace / 'candidate'
    if candidate.exists():
        raise ValueError('Candidate already exists; preserve build evidence')
    flash = json.loads((build / 'flasher_args.json').read_text())
    images = flash['flash_files']
    if not isinstance(images, dict) or not images:
        raise ValueError('Empty flash image set')
    artifacts = {}
    def add(source, name):
        if not source.is_file() or source.is_symlink():
            raise ValueError(f'Missing or unsafe candidate artifact: {source}')
        if name in artifacts or name == 'manifest.json':
            raise ValueError(f'Duplicate candidate artifact: {name}')
        artifacts[name] = source
    for offset, name in images.items():
        int(offset, 0)
        path = relative_path(name)
        if path.suffix != '.bin':
            raise ValueError(f'Unexpected flash image type: {name}')
        source = build / path
        if not source.resolve().is_relative_to(build.resolve()):
            raise ValueError(f'Flash image escapes build: {name}')
        add(source, path.as_posix())
    for name in ('flasher_args.json', 'flash_args', 'project_description.json'):
        add(build / name, name)
    project = json.loads((build / 'project_description.json').read_text())['project_name']
    elf = relative_path(project + '.elf')
    add(build / elf, elf.as_posix())
    for name in ('sdkconfig', 'dependencies.lock', 'main/idf_component.yml'):
        add(firmware / name, 'configuration/' + name)
    add(workspace / 'input-snapshot.json', 'inputs/input-snapshot.json')
    for name in inventory(workspace / 'inputs'):
        add(workspace / 'inputs' / name, 'inputs/' + name)
    # Archive patch bytes as well as their source and resulting inventories.
    for name in inventory(firmware / 'patches'):
        add(firmware / 'patches' / name, 'patches/' + name)
    inputs = json.loads((workspace / 'patch-inputs.json').read_text())
    extensions = inputs['extensions']
    if extensions.get('profile') == 'private' and extensions.get('redistributable') is not False:
        raise ValueError('Private candidate must declare redistributable=false')
    reliability_fixture = inputs.get('reliability_fixture')
    image_kind = 'test_image' if reliability_fixture else 'product_candidate'
    manifest = {'schema_version': 1, 'status': 'built_test_image' if reliability_fixture else 'built_candidate',
                'image_kind': image_kind, 'extensions': extensions,
                'reliability_fixture': reliability_fixture, 'patch_set': inputs.get('patch_set'),
                'deployed': False, 'physical_validation': False,
                'filesystem_role': 'fresh filesystem; not a device migration image',
                'input_fingerprint': fingerprint, 'flash_files': images,
                'config_flags': [line for line in (firmware / 'sdkconfig').read_text().splitlines()
                                 if line.startswith('CONFIG_') or line.startswith('# CONFIG_')],
                'artifacts': {name: {'bytes': source.stat().st_size, 'sha256': digest(source)}
                              for name, source in sorted(artifacts.items())}}
    manifest['image_identity'] = hashlib.sha256(json.dumps(
        {key: manifest.get(key) for key in ('image_kind', 'input_fingerprint', 'patch_set', 'reliability_fixture')},
        sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    pending = workspace / 'candidate.pending'
    if pending.exists():
        raise ValueError('Incomplete candidate archive exists; preserve failure evidence')
    pending.mkdir()
    for name, source in artifacts.items():
        target = pending / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        if digest(target) != manifest['artifacts'][name]['sha256']:
            raise ValueError(f'Candidate copy mismatch: {name}')
    (pending / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    pending.rename(candidate)
    return candidate


def build_prepared(workspace, patch_set, display_buffer_height=40):
    workspace = workspace.resolve()
    firmware = workspace / 'firmware'
    subprocess.run(['idf.py', '-C', str(firmware), 'reconfigure'], check=True)
    verify_registry_lock(workspace / 'inputs/dependencies.original.lock', firmware / 'dependencies.lock', patch_set, root=workspace)
    if patch_set == 'production':
        verify_storage_config((firmware / 'sdkconfig').read_text())
        verify_hid_config((firmware / 'sdkconfig').read_text())
        verify_performance_config((firmware / 'sdkconfig').read_text())
    if patch_set in ('production', 'audio-candidate', 'display-candidate', 'store-candidate', 'gui-candidate', 'scheduler-candidate'):
        verify_audio_config((firmware / 'sdkconfig').read_text(), display_buffer_height=display_buffer_height,
                            voice=patch_set in VOICE_PATCH_SETS)
    if patch_set in VOICE_PATCH_SETS:
        generated_audio = firmware / 'components/gen_bmgr_codes/gen_board_device_config.c'
        configured_audio = generated_audio.read_text()
        if configure_voice_input(configured_audio) != configured_audio:
            raise ValueError('Configured product microphone channels changed after reconfigure')
    glyph_errors = check_glyphs(workspace, (firmware / 'sdkconfig').read_text())
    if glyph_errors:
        raise ValueError('Configured glyph coverage failed: ' + '\n'.join(glyph_errors))
    verify_inputs(workspace)
    verify_selected_components(workspace, patch_set)
    subprocess.run(['idf.py', '-C', str(firmware), 'build'], check=True)
    verify_registry_lock(workspace / 'inputs/dependencies.original.lock', firmware / 'dependencies.lock', patch_set, root=workspace)
    verify_selected_components(workspace, patch_set)
    return archive_candidate(workspace)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    parser.add_argument('--sdkconfig', required=True, type=Path,
                        help='existing board-configured sdkconfig; copied with documented patch-set settings')
    parser.add_argument('--managed-components', type=Path,
                        help='pristine locked inputs prepared separately from IDF configuration')
    parser.add_argument('--prepare-only', action='store_true')
    parser.add_argument('--reliability-fixture', choices=RELIABILITY_MODES,
                        help='test only: inject a selected probe before freezing isolated inputs; never deploy as ordinary firmware')
    parser.add_argument('--patch-set', choices=PATCH_SETS, default='production',
                        help='production includes accepted display/audio fixes; baseline preserves the prior minimal patch set; candidates are explicit subsets')
    parser.add_argument('--display-buffer-height', type=int, choices=(40, 80), default=40, help='explicit display buffer trial; product default is 40')
    parser.add_argument('--display-single-buffer', action='store_true', help='explicit single-buffer trial; otherwise preserve board buffering')
    args = parser.parse_args()
    try:
        firmware = stage(ROOT, args.workspace, args.sdkconfig.resolve(), args.patch_set, display_buffer_height=args.display_buffer_height, display_single_buffer=args.display_single_buffer, reliability_fixture=args.reliability_fixture, managed_components=args.managed_components)
        print(f'Prepared firmware: {firmware}', flush=True)
        if not args.prepare_only:
            candidate = build_prepared(args.workspace, args.patch_set, args.display_buffer_height)
            print(f'Built candidate: {candidate}', flush=True)
            print(f'Verified patched components: {[item[0] for item in patches_for(args.workspace, args.patch_set)]}', flush=True)
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as error:
        parser.exit(1, f'Patched build failed: {error}\n')


if __name__ == '__main__':
    main()
