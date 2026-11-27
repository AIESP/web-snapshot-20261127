#!/usr/bin/env python3
"""Check the fresh-history material and fixed-snapshot deployment contracts."""
from pathlib import Path
import unittest
import yaml

ROOT = Path(__file__).resolve().parents[1]


class Workflows(unittest.TestCase):
    def workflow(self, name):
        # BaseLoader preserves GitHub's `on` key (YAML 1.1 otherwise reads it as True).
        return yaml.load((ROOT / '.github/workflows' / name).read_text(), Loader=yaml.BaseLoader)

    def test_every_checkout_assembles_pinned_materials(self):
        expected = {'ci.yml': 'full', 'pages.yml': 'full', 'check-firmware-update.yml': 'full', 'release.yml': 'runtime'}
        for name, profile in expected.items():
            with self.subTest(workflow=name):
                workflow = self.workflow(name)
                checkouts = 0
                for job in workflow['jobs'].values():
                    steps = job.get('steps', [])
                    for index, step in enumerate(steps):
                        if step.get('uses', '').startswith('actions/checkout@'):
                            checkouts += 1
                            self.assertEqual(step['with']['submodules'], 'recursive')
                            self.assertIn('material-workspace.py assemble --profile ' + profile, steps[index + 1]['run'])
                self.assertGreater(checkouts, 0)

    def test_pages_deploys_exact_snapshot_without_sync(self):
        workflow = self.workflow('pages.yml')
        self.assertNotIn('schedule', workflow['on'])
        self.assertNotIn('firmware-catalog', workflow['jobs'])
        steps = workflow['jobs']['build']['steps']
        checkout = next(s for s in steps if s.get('uses', '').startswith('actions/checkout@'))
        self.assertEqual(checkout['with']['ref'], '${{ github.sha }}')
        runs = '\n'.join(s.get('run', '') for s in steps)
        self.assertNotIn('sync-firmware-catalog', runs)
        self.assertIn('stage-platform-pages.mjs web', runs)
        self.assertIn('check-staged-model-assets.mjs web', runs)
        self.assertIn('check-evidence-privacy.mjs --material-manifest', runs)
        upload = next(s for s in steps if s.get('uses', '').startswith('actions/upload-pages-artifact@'))
        self.assertTrue(upload['with']['path'].startswith('${{ runner.temp }}/'))
        self.assertNotEqual(upload['with']['path'], 'web')
        stage = (ROOT / 'tools/stage-platform-pages.mjs').read_text()
        self.assertIn('publishedByteLimit:1_000_000_000', stage)

    def test_firmware_watch_preserves_manual_schedule_and_lock_refresh(self):
        workflow = self.workflow('check-firmware-update.yml')
        for trigger in ['workflow_dispatch', 'workflow_call', 'schedule']:
            self.assertIn(trigger, workflow['on'])
        steps = workflow['jobs']['sync']['steps']
        save = next(s for s in steps if s.get('id') == 'save')['run']
        refresh = save.index('material-workspace.py refresh-core-lock')
        self.assertLess(refresh, save.index('git add config/material-workspace.json'))
        self.assertLess(refresh, save.index('git push origin HEAD:main'))
        dispatch = next(s for s in steps if 'gh workflow run pages.yml' in s.get('run', ''))
        self.assertIn("github.event_name == 'schedule'", dispatch['if'])
        self.assertIn('git ls-remote origin refs/heads/main', save)
        self.assertNotIn('--force', save)


if __name__ == '__main__':
    unittest.main()
