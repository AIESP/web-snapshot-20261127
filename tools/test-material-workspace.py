#!/usr/bin/env python3
"""Round-trip real files, shared accessory roles, integrity and overwrite boundaries."""
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('material_workspace', Path(__file__).with_name('material-workspace.py'))
workspace = importlib.util.module_from_spec(spec)
spec.loader.exec_module(workspace)


class MaterialWorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name)
        self.source = self.base / 'source'
        self.source.mkdir()
        self.put('.gitignore', 'target/\n*.png\n')
        self.put('README.md', 'fixture\n')
        self.put('docs/assets/logo.png', b'previously tracked logo')
        self.put('tools/run.sh', '#!/bin/sh\nexit 0\n')
        (self.source / 'tools/run.sh').chmod(0o755)
        product = {'id': 'waveshare-board', 'manufacturer': 'Waveshare', 'name': 'Board',
                   'model': {'url': './assets/waveshare-board/model.json'}}
        dual = {'id': 'm5stack-u202', 'manufacturer': 'M5Stack', 'name': 'Programmable unit',
                'model': {'url': './assets/m5stack-u202/model.json'}}
        accessory = {'id': 'm5stack-unit-c6l-u202', 'manufacturer': 'M5Stack', 'name': 'C6L accessory',
                     'visual': {'modelUrl': './assets/m5stack-u202/model.json'},
                     'catalogRoles': {'productId': 'm5stack-u202', 'accessoryId': 'm5stack-unit-c6l-u202'}}
        self.json('web/platform/catalog/products.json', {'items': [product, dual]})
        self.json('web/platform/catalog/accessories.json', {'items': [accessory]})
        for identity in ['waveshare-board', 'm5stack-u202']:
            self.json(f'web/platform/assets/{identity}/model.json',
                      {'binary': 'geometry.bin', 'parts': [], 'unit': 'mm', 'strideFloats': 6,
                       'referencePhotos': ['legacy descriptive reference',
                                           {'file': 'reference.png', 'sourceSha256': workspace.digest(b'original photograph')}]})
            self.put(f'web/platform/assets/{identity}/geometry.bin', b'geometry bytes')
            self.put(f'web/platform/assets/{identity}/reference.png', b'cropped photograph')
            self.json(f'web/platform/assets/{identity}/model-plan.json', {'original': True})
            self.put(f'web/platform/assets/{identity}/source.step', b'original CAD')
            self.put(f'web/platform/assets/{identity}/SOURCE-RIGHTS.txt', 'retained rights\n')
        self.put('web/platform/assets/waveshare-board/another-source.step', b'original CAD')
        self.put('web/platform/assets/waveshare-board/copied-geometry.bin', b'geometry bytes')
        self.json('web/platform/knowledge/waveshare-board.json', {'manufacturer': 'Waveshare'})
        self.put('docs/platform/evidence/result.json', '{"retained":true}\n')
        self.put('docs/research/result-copy.json', '{"retained":true}\n')
        self.put('.github/workflows/ci.yml', 'jobs:\n  checks:\n    steps:\n      - uses: actions/checkout@v4\n      - run: echo check\n')
        self.put('.github/workflows/pages.yml', 'jobs:\n  build:\n    steps:\n      - uses: actions/checkout@v4\n        with:\n          ref: pinned\n      - run: echo stage\n')
        self.git('init', '-q')
        self.git('add', '--force', '.')
        self.git('-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-qm', 'fixture')
        self.put('target/private-cache.bin', b'excluded build/download cache')
        self.put('untracked-local-update.txt', b'excluded unfinished work')
        self.exported = self.base / 'exported'
        self.report = workspace.export_workspace(self.source, self.exported)
        self.core = self.exported / 'core'

    def tearDown(self):
        self.temporary.cleanup()

    def git(self, *args):
        return subprocess.check_output(['git', *args], cwd=self.source)

    def put(self, name, value):
        path = self.source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(value.encode() if isinstance(value, str) else value)

    def json(self, name, value):
        self.put(name, json.dumps(value, indent=2) + '\n')

    def module(self, identity):
        return self.core / workspace.module_path(identity)

    def change_manifest(self, identity, change):
        path = self.module(identity) / 'manifest.json'
        manifest = json.loads(path.read_text())
        change(manifest)
        workspace.write_json(path, manifest)
        lock_path = self.core / workspace.LAYOUT
        lock = json.loads(lock_path.read_text())
        next(m for m in lock['modules'] if m['id'] == identity)['manifestSha256'] = workspace.digest(path.read_bytes())
        workspace.write_json(lock_path, lock)

    def test_runtime_then_full_round_trip_and_idempotence(self):
        result = workspace.assemble(self.core, 'runtime')
        self.assertGreater(result['createdFiles'], 0)
        self.assertTrue((self.core / 'web/platform/assets/waveshare-board/geometry.bin').is_file())
        self.assertFalse((self.core / 'web/platform/assets/waveshare-board/source.step').exists())
        self.assertFalse((self.core / 'docs/research/result-copy.json').exists())
        self.assertTrue(workspace.verify(self.core, 'runtime')['allBytesAndModesVerified'])
        workspace.assemble(self.core, 'full')
        self.assertTrue(workspace.verify(self.core, 'full')['allBytesAndModesVerified'])
        self.assertEqual(workspace.assemble(self.core, 'full')['createdFiles'], 0)
        self.assertEqual((self.core / 'tools/run.sh').stat().st_mode & 0o777, 0o755)
        self.assertFalse((self.core / 'untracked-local-update.txt').exists())
        self.assertFalse((self.core / '.git').exists())
        for row in self.git('ls-files', '-z').split(b'\0'):
            if row and row.decode() not in self.report['intentionalCoreOverlays']:
                self.assertEqual((self.core / row.decode()).read_bytes(), (self.source / row.decode()).read_bytes())

    def test_accessory_and_controller_share_one_model_with_reserved_directories(self):
        runtime = self.module('m5stack-runtime')
        self.assertTrue((runtime / 'controllers/m5stack-u202/index.json').is_file())
        self.assertTrue((runtime / 'accessories/m5stack-unit-c6l-u202/index.json').is_file())
        owners = json.loads((runtime / 'shared/model-owners.json').read_text())['m5stack-u202']
        self.assertEqual({o['role'] for o in owners}, {'controllers', 'accessories'})
        self.assertTrue((self.module('lilygo-sources') / 'accessories/README.md').is_file())
        manifest = json.loads((runtime / 'manifest.json').read_text())
        self.assertEqual(sum(e['path'].endswith('/m5stack-u202/model.json') for e in manifest['files']), 1)

    def test_identical_objects_stored_once_and_runtime_independent_of_sources(self):
        sources = json.loads((self.module('waveshare-sources') / 'manifest.json').read_text())
        steps = [e['storage'] for e in sources['files'] if e['path'].endswith('.step')]
        self.assertEqual(steps[0], steps[1])
        alias = next(e for e in sources['files'] if e['path'].endswith('copied-geometry.bin'))
        self.assertEqual(alias['storage']['module'], 'waveshare-runtime')
        self.assertGreater(self.report['identicalMaterialBytesRemoved'], 0)
        shutil_path = self.module('waveshare-sources')
        shutil_path.rename(shutil_path.with_name('temporarily-unavailable'))
        workspace.assemble(self.core, 'runtime')
        with self.assertRaisesRegex(ValueError, 'Missing material module'):
            workspace.assemble(self.core, 'full')

    def test_internal_firmware_target_joins_existing_accessory_without_duplicate_entity(self):
        override = {'schemaVersion': 1, 'products': {'m5stack-u202': {
            'roles': ['accessories'], 'accessoryId': 'm5stack-unit-c6l-u202',
            'basis': 'Fixture accessory with an internal firmware target',
            'references': ['web/platform/assets/m5stack-u202/SOURCE-RIGHTS.txt']}}}
        self.json('tools/material-role-overrides.json', override)
        self.git('add', '.')
        self.git('commit', '-qm', 'fixture accessory role')
        destination = self.base / 'accessory-only'
        report = workspace.export_workspace(self.source, destination)
        brand = next(item for item in report['brands'] if item['id'] == 'm5stack')
        self.assertEqual((brand['controllers'], brand['accessories']), (0, 1))
        index = destination / 'core/materials/m5stack/runtime/accessories/m5stack-unit-c6l-u202/index.json'
        entity = json.loads(index.read_text())
        self.assertEqual(entity['internalFirmwareTargets'][0]['id'], 'm5stack-u202')
        workspace.assemble(destination / 'core', 'full')
        self.assertTrue(workspace.verify(destination / 'core', 'full')['allBytesAndModesVerified'])
        override['products']['m5stack-u202']['accessoryId'] = 'missing-accessory'
        self.json('tools/material-role-overrides.json', override)
        records = [{'path': name.decode()} for name in self.git('ls-files', '-z').split(b'\0') if name]
        with self.assertRaisesRegex(ValueError, 'existing same-brand accessory'):
            workspace.inventory(self.source, records)

    def test_modified_existing_output_aborts_before_other_files_are_created(self):
        path = self.core / 'web/platform/assets/waveshare-board/geometry.bin'
        path.parent.mkdir(parents=True)
        path.write_bytes(b'local unfinished change')
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            workspace.assemble(self.core, 'runtime')
        self.assertEqual(path.read_bytes(), b'local unfinished change')
        self.assertFalse((self.core / 'web/platform/assets/m5stack-u202/model.json').exists())

    def test_corrupt_object_and_manifest_are_rejected(self):
        manifest_path = self.module('waveshare-runtime') / 'manifest.json'
        manifest = json.loads(manifest_path.read_text())
        entry = next(e for e in manifest['files'] if e['path'].endswith('/geometry.bin'))
        obj = self.module(entry['storage']['module']) / entry['storage']['path']
        obj.write_bytes(b'wrong object')
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            workspace.assemble(self.core, 'runtime')
        manifest_path.write_text('{}')
        with self.assertRaisesRegex(ValueError, 'manifest changed'):
            workspace.assemble(self.core, 'runtime')

    def test_accessory_index_is_part_of_the_locked_material_package(self):
        index = self.module('m5stack-runtime') / 'accessories/m5stack-unit-c6l-u202/index.json'
        index.write_text('{"wrongRole": true}')
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            workspace.assemble(self.core, 'runtime')

    def test_path_traversal_and_core_overwrite_are_rejected(self):
        for name in ['../escape', '/absolute', 'objects/../../escape', 'objects\\escape', './escape', 'objects//escape']:
            with self.subTest(name=name), self.assertRaises(ValueError):
                workspace.safe_path(self.core, name)
        self.change_manifest('waveshare-runtime', lambda m: m['files'][0].update(path='tools/run.sh'))
        with self.assertRaisesRegex(ValueError, 'cannot overwrite core'):
            workspace.assemble(self.core, 'runtime')

    def test_symlink_source_and_destination_are_rejected(self):
        external = self.base / 'external'
        external.mkdir()
        (self.core / 'web/platform/assets').symlink_to(external, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'symlink'):
            workspace.assemble(self.core, 'runtime')
        (self.core / 'web/platform/assets').unlink()
        manifest = json.loads((self.module('waveshare-runtime') / 'manifest.json').read_text())
        entry = manifest['files'][0]
        obj = self.module(entry['storage']['module']) / entry['storage']['path']
        obj.unlink()
        obj.symlink_to(self.source / entry['path'])
        with self.assertRaisesRegex(ValueError, 'symlink'):
            workspace.assemble(self.core, 'runtime')

    def test_dirty_tracked_snapshot_and_reexport_do_not_overwrite(self):
        self.put('README.md', 'unfinished tracked change')
        with self.assertRaisesRegex(ValueError, 'differs from HEAD'):
            workspace.export_workspace(self.source, self.base / 'another-export')
        with self.assertRaisesRegex(ValueError, 'already exists'):
            workspace.export_workspace(self.source, self.exported)

    def test_future_ci_bootstrap_keeps_the_existing_ref(self):
        page = (self.core / '.github/workflows/pages.yml').read_text()
        self.assertIn('ref: pinned', page)
        self.assertEqual(page.count('submodules: recursive'), 1)
        self.assertEqual(page.count('material-workspace.py assemble --profile full'), 1)

    def test_fresh_index_preserves_tracked_png_but_excludes_material_payloads(self):
        metadata = self.base / 'fresh-index.git'
        subprocess.run(['git', 'init', '--bare', '-q', str(metadata)], check=True)
        command = ['git', '--git-dir=' + str(metadata), '--work-tree=' + str(self.core)]
        added = subprocess.check_output(command + ['ls-files', '--others', '--exclude-standard', '-z'], cwd=self.core)
        names = {name.decode() for name in added.split(b'\0') if name}
        self.assertIn('docs/assets/logo.png', names)
        self.assertIn('config/material-workspace.json', names)
        self.assertFalse(any(name.startswith(('materials/', 'archives/')) for name in names))
        self.assertEqual(self.report['freshIndexIgnoreExceptions'], ['docs/assets/logo.png'])

    def test_product_listing_can_be_an_accessory_without_changing_the_catalog(self):
        _, records = workspace.tracked_snapshot(self.source)
        overrides = {'schemaVersion': 1, 'products': {'waveshare-board': {
            'roles': ['accessories'], 'basis': 'Fixture explicitly describes an external-host module',
            'references': ['web/platform/knowledge/waveshare-board.json']}}}
        self.json('tools/material-role-overrides.json', overrides)
        info = workspace.inventory(self.source, records)
        self.assertEqual(info['entities']['waveshare']['controllers'], [])
        self.assertEqual(info['entities']['waveshare']['accessories'][0]['id'], 'waveshare-board')
        self.assertEqual(info['entities']['waveshare']['accessories'][0]['catalog'], 'web/platform/catalog/products.json')
        overrides['products']['waveshare-board']['roles'] = ['controllers', 'accessories']
        self.json('tools/material-role-overrides.json', overrides)
        info = workspace.inventory(self.source, records)
        self.assertEqual(len(info['owners']['waveshare-board']), 2)
        overrides['products']['unknown-id'] = overrides['products']['waveshare-board']
        self.json('tools/material-role-overrides.json', overrides)
        with self.assertRaisesRegex(ValueError, 'absent product'):
            workspace.inventory(self.source, records)


if __name__ == '__main__':
    unittest.main()
