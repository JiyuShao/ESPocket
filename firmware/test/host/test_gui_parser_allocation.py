"""Exercise the locked GUI parser's allocation budget and document compatibility."""
import copy
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts/firmware'))
from prepare_patched_component import prepare

SOURCE = ROOT / 'firmware/managed_components/espressif__brookesia_gui_interface'
MANIFEST = ROOT / 'firmware/patches/espressif__brookesia_gui_interface/0.8.2/manifest.json'
HARNESS = r'''
#include <cstdio>
#include <cstdlib>
#include <new>
#include "brookesia/gui_interface/parser.hpp"
struct alignas(std::max_align_t) Allocation { size_t size; };
size_t live_bytes = 0, peak_bytes = 0, budget_bytes = 0;
void *operator new(size_t size) {
    if (budget_bytes && (live_bytes > budget_bytes || size > budget_bytes - live_bytes))
        throw std::bad_alloc();
    auto *block = static_cast<Allocation *>(std::malloc(sizeof(Allocation) + size));
    if (!block) throw std::bad_alloc();
    block->size = size;
    live_bytes += size;
    peak_bytes = std::max(peak_bytes, live_bytes);
    return block + 1;
}
void operator delete(void *pointer) noexcept {
    if (!pointer) return;
    auto *block = static_cast<Allocation *>(pointer) - 1;
    live_bytes -= block->size;
    std::free(block);
}
void *operator new[](size_t size) { return ::operator new(size); }
void operator delete[](void *pointer) noexcept { ::operator delete(pointer); }
void operator delete(void *pointer, size_t) noexcept { ::operator delete(pointer); }
void operator delete[](void *pointer, size_t) noexcept { ::operator delete(pointer); }
void print_metrics(bool oom) {
    std::printf("{\"peak\":%zu,\"retained\":%zu,\"oom\":%s}\n",
                peak_bytes, live_bytes, oom ? "true" : "false");
}
int main(int argc, char **argv) {
    if (argc != 3 && argc != 4) return 3;
    budget_bytes = std::strtoull(argv[2], nullptr, 10);
    try {
        esp_brookesia::gui::Environment environment{.width_px=466, .height_px=466};
        if (argc == 4) {
            const auto colors = boost::json::parse(argv[3]).as_object();
            for (const auto &entry : colors) environment.colors[std::string(entry.key())] = std::string(entry.value().as_string());
        }
        auto result = esp_brookesia::gui::parse_document_file_with_metadata(argv[1], environment);
        budget_bytes = 0;
        print_metrics(false);
        boost::json::value spec;
        if (result) {
            spec = esp_brookesia::lib_utils::describe_to_json(result->document);
            spec.as_object()["constants"] = result->document.constants;
            spec.as_object()["dependency_files"] =
                esp_brookesia::lib_utils::describe_to_json(result->dependency_files);
        } else {
            spec = boost::json::object{{"error", result.error()}};
        }
        const auto output = boost::json::serialize(spec);
        std::puts(output.c_str());
        return result ? 0 : 1;
    } catch (const std::bad_alloc &) {
        budget_bytes = 0;
        print_metrics(true);
        return 2;
    }
}
'''
STORAGE = r'''
#pragma once
#include <expected>
#include <fstream>
#include <iterator>
#include <string>
namespace esp_brookesia::service::helper {
struct Storage {
    static std::expected<std::string, std::string> fs_read_text(const std::string &path) {
        std::ifstream stream(path, std::ios::binary);
        if (!stream) return std::unexpected("missing file: " + path);
        return std::string(std::istreambuf_iterator<char>(stream), {});
    }
};
}
'''


def build(component, directory, dependencies=None):
    directory.mkdir()
    shims = directory / 'shims'
    files = {
        'brookesia/service_helper/system/storage.hpp': STORAGE,
        'brookesia/lib_utils/check.hpp': '#pragma once\n',
        'brookesia/lib_utils/log.hpp': '#pragma once\n' + ''.join(
            f'#define {name}(...)\n' for name in [
                'BROOKESIA_LOG_TRACE_GUARD', 'BROOKESIA_LOGD', 'BROOKESIA_LOGI',
                'BROOKESIA_LOGW', 'BROOKESIA_LOGE']),
    }
    for relative, contents in files.items():
        target = shims / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(contents)
    harness, boost = directory / 'probe.cpp', directory / 'boost.cpp'
    harness.write_text(HARNESS)
    boost.write_text('#include <boost/json/src.hpp>\n')
    components = Path(dependencies) if dependencies else ROOT / 'firmware/managed_components'
    utils = components / ('brookesia_lib_utils' if dependencies else 'espressif__brookesia_lib_utils')
    boost_include = components / ('esp-boost/src' if dependencies else 'espressif__esp-boost/src')
    command = [os.environ.get('CXX', 'clang++'), '-std=c++23', '-O2', '-DBOOST_NO_USER_CONFIG']
    for include in [shims, component / 'include', component / 'src', utils / 'include',
                    boost_include]:
        command.extend(['-I', str(include)])
    command.extend(str(component / 'src' / name) for name in [
        'parser.cpp', 'parser_assets.cpp', 'parser_json.cpp', 'parser_node.cpp',
        'parser_style.cpp', 'validator.cpp', 'binding.cpp'])
    binary = directory / 'probe'
    command.extend([str(harness), str(boost), str(utils / 'src/describe_helpers.cpp'), '-o', str(binary)])
    subprocess.run(command, check=True, timeout=180)
    return binary


def fixture():
    leaf = {'type': 'viewTemplate', 'id': 'leaf', 'node': {
        'type': 'label', 'interactionRefs': ['disabled'],
        'labelProps': {'text': 'allocation-fixture-' + 'text-' * 12}}}
    children = [{'type': 'templateRef', 'id': f'leaf_{index}', 'templateId': 'leaf'}
                for index in range(17)]
    branch = {'type': 'viewTemplate', 'id': 'branch',
              'node': {'type': 'container', 'children': children}}
    nested = {'type': 'container', 'id': 'rows', 'children': [
        {'type': 'container', 'id': f'branch_{index}', 'children': copy.deepcopy(children)}
        for index in range(17)] + [
        {'type': 'templateRef', 'id': 'nested_template', 'templateId': 'branch'}]}
    for depth in range(5):
        nested = {'type': 'container', 'id': f'level_{depth}', 'children': [nested]}
    return {'version': '0.1.1', 'assets': [
        {'type': 'constant', 'data': {'marker': 'fixture'}},
        {'type': 'interactionTemplate', 'id': 'disabled',
         'commonProps': {'disabled': True, 'clickable': False}},
        leaf, branch, {'type': 'viewScreen', 'id': 'main', 'children': [nested]}]}


def exercise(binary, source, budget=0, colors=None):
    args = [str(binary), str(source), str(budget)]
    if colors is not None:
        args.append(json.dumps(colors))
    result = subprocess.run(args,
                            capture_output=True, text=True, timeout=15)
    lines = result.stdout.splitlines()
    if result.returncode not in (0, 1, 2) or not lines:
        raise AssertionError(result.stdout + result.stderr)
    metrics = json.loads(lines[0])
    spec = json.loads(lines[1]) if len(lines) > 1 else None
    def normalize_defaults(value):
        # The added optional sampling setting defaults to existing behavior.
        # Ignore that default in comparisons with the locked upstream parser.
        if isinstance(value, dict):
            if value.get('antialias') is True:
                del value['antialias']
            for child in value.values():
                normalize_defaults(child)
        elif isinstance(value, list):
            for child in value:
                normalize_defaults(child)
    normalize_defaults(spec)
    return result.returncode, metrics, json.dumps(spec, sort_keys=True) if spec is not None else None


class GuiParserAllocationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temporary = tempfile.TemporaryDirectory(prefix='espocket-gui-parser-')
        cls.addClassCleanup(temporary.cleanup)
        cls.directory = Path(temporary.name)
        patched = prepare(SOURCE, MANIFEST, cls.directory / 'patched')
        cls.upstream = build(SOURCE, cls.directory / 'upstream-build')
        cls.patched = build(patched, cls.directory / 'patched-build')

    def test_native_app_gui_documents_parse_with_product_parser(self):
        documents = sorted((ROOT / 'firmware/native_apps').glob('*/resources/gui.json'))
        self.assertTrue(documents)
        for source in documents:
            with self.subTest(app=source.parents[1].name):
                status, _, spec = exercise(self.patched, source)
                self.assertEqual(status, 0, spec)

    def test_product_settings_document_parses_with_product_parser(self):
        source = ROOT / 'firmware/native_apps/settings/package/res/root.json'
        status, _, spec = exercise(self.patched, source)
        self.assertEqual(status, 0, spec)
        paths = set()

        def visit(node, parent=''):
            path = parent + '/' + node['id']
            paths.add(path)
            for child in node['children']:
                visit(child, path)

        for screen in json.loads(spec)['screens']:
            visit(screen)
        for locale in sorted((source.parent / 'i18n').glob('*.json')):
            for binding in json.loads(locale.read_text())['updates']:
                with self.subTest(locale=locale.name, path=binding['path']):
                    self.assertIn(binding['path'], paths)

    def test_shell_document_with_generated_watch_faces_parses_with_product_parser(self):
        shell = ROOT / 'firmware/components/shell_circular'
        document = json.loads((shell / 'resources/gui.json').read_text())
        catalog = (shell / 'src/generated/watch_face_catalog.cpp').read_text()
        templates = re.search(r'R"watchfaces\((.*?)\)watchfaces"', catalog, re.DOTALL)
        self.assertIsNotNone(templates)
        # Match the production Shell descriptor's merge, including every
        # generated template rather than an independent synthetic image node.
        generated = json.loads(templates.group(1))
        document['assets'].extend(generated)
        source = self.directory / 'shell-with-watch-faces.json'
        source.write_text(json.dumps(document))
        status, _, spec = exercise(self.patched, source)
        self.assertEqual(status, 0, spec)
        # The explicit sampling override belonged to the removed private
        # template. Validate the standalone template IDs through the parser.
        expected_ids = {template['id'] for template in generated}
        self.assertTrue(expected_ids)
        parsed_ids = {template['id'] for template in json.loads(spec)['templates']}
        self.assertLessEqual(expected_ids, parsed_ids)

    def test_image_sampling_is_typed_and_defaults_to_existing_behavior(self):
        source = self.directory / 'sampling.json'
        for setting, accepted in [(False, True), (True, True), ('false', False), (0, False)]:
            with self.subTest(setting=setting):
                source.write_text(json.dumps({'version':'0.1.0','assets':[{
                    'type':'viewScreen','id':'main','children':[{
                        'type':'image','id':'pixel','imageProps':{'antialias':setting}}]}]}))
                status, _, spec = exercise(self.patched, source)
                self.assertEqual(status, 0 if accepted else 1, spec)
                if setting is False:
                    self.assertIn('"antialias": false', spec)

    def test_nested_templates_fit_budget_without_changing_expanded_document(self):
        source = self.directory / 'nested.json'
        source.write_text(json.dumps(fixture()))
        status, original, spec = exercise(self.upstream, source)
        self.assertEqual(status, 0)
        status, candidate, candidate_spec = exercise(self.patched, source)
        self.assertEqual(status, 0)
        self.assertEqual(candidate_spec, spec)
        document = json.loads(spec)
        self.assertEqual(document['constants'], {'marker': 'fixture'})
        self.assertEqual(document['templates'][0]['common_props']['disabled'], True)
        budget = original['peak'] * 2 // 3
        status, rejected, rejected_spec = exercise(self.upstream, source, budget)
        self.assertEqual(status, 2)
        self.assertTrue(rejected['oom'])
        self.assertIsNone(rejected_spec)
        status, accepted, accepted_spec = exercise(self.patched, source, budget)
        self.assertEqual(status, 0, accepted)
        self.assertFalse(accepted['oom'])
        self.assertLessEqual(accepted['peak'], budget)
        self.assertEqual(accepted_spec, spec)
        self.assertLessEqual(candidate['retained'], original['retained'] * 2 // 3)

    def test_interaction_reference_success_and_errors_match_upstream(self):
        cases = [
            ({}, None), ({'interactionRefs': []}, None),
            ({'interactionRefs': ['disabled']}, None),
            ({'interactionRefs': 'disabled'}, "Field 'interactionRefs' must be an array"),
            ({'interactionRefs': None}, "Field 'interactionRefs' must be an array"),
            ({'interactionRefs': ['disabled', 1]}, "Field 'interactionRefs' must only contain strings"),
            ({'interactionRefs': ['missing']}, 'Node references missing interactionTemplate: missing'),
            ({'interaction_refs': ['disabled']}, None),
            ({'interaction_refs': 1}, None),
            ({'interactionRefs': 1, 'interaction_refs': []}, "Field 'interactionRefs' must be an array"),
        ]
        for location in ['screen', 'child']:
            for fields, error in cases:
                with self.subTest(location=location, fields=fields):
                    document = fixture()
                    screen = {'type': 'viewScreen', 'id': 'main', 'children': [
                        {'type': 'container', 'id': 'child'}]}
                    target = screen if location == 'screen' else screen['children'][0]
                    target.update(fields)
                    document['assets'][-1] = screen
                    source = self.directory / 'compatibility.json'
                    source.write_text(json.dumps(document))
                    original = exercise(self.upstream, source)
                    candidate = exercise(self.patched, source)
                    self.assertEqual(candidate[0], original[0])
                    self.assertEqual(candidate[2], original[2])
                    self.assertEqual(original[0], 1 if error else 0)
                    parsed = json.loads(original[2])
                    if error:
                        self.assertTrue(parsed['error'].endswith(error), parsed)
                    elif fields.get('interactionRefs') == ['disabled']:
                        node = parsed['screens'][0]
                        if location == 'child':
                            node = node['children'][0]
                        self.assertTrue(node['common_props']['disabled'])
                        self.assertFalse(node['common_props']['clickable'])



class NativeSettingsReadonlyParserTest(unittest.TestCase):
    """Narrow product resource check using explicitly verified existing inputs."""
    @classmethod
    def setUpClass(cls):
        inputs = os.environ.get('ESPOCKET_SETTINGS_PARSER_INPUTS')
        if not inputs:
            raise unittest.SkipTest('set ESPOCKET_SETTINGS_PARSER_INPUTS to verified read-only dependencies')
        temporary = tempfile.TemporaryDirectory(prefix='settings-native-parser-')
        cls.addClassCleanup(temporary.cleanup)
        cls.patched = build(Path(inputs)/'brookesia_gui_interface', Path(temporary.name)/'build', dependencies=inputs)

    test_product_settings_document_parses_with_product_parser = GuiParserAllocationTest.test_product_settings_document_parses_with_product_parser

if __name__ == '__main__':
    unittest.main()
