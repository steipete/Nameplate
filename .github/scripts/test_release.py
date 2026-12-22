import base64
from contextlib import ExitStack
import hashlib
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location('release', Path(__file__).with_name('release.py'))
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


class ReleasePolicyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.root_patch = patch.object(release, 'ROOT', self.root)
        self.root_patch.start()
        self.config_patch = patch.object(release, 'CONFIG', dict(release.CONFIG, app='BlackBar'))
        self.config_patch.start()
        (self.root / 'version.env').write_text('MARKETING_VERSION=1.2.3\nBUILD_NUMBER=12\n')
        (self.root / 'CHANGELOG.md').write_text('# Changelog\n\n## 1.2.3 - 2026-01-01\n\n- A real change.\n\n## 1.2.2 - 2025-12-01\n\n- Old.\n')
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(self.root_patch.stop)
        self.addCleanup(self.config_patch.stop)

    def test_minos_does_not_include_linker_tool_version(self):
        load = """Load command 10
          cmd LC_BUILD_VERSION
      cmdsize 32
     platform 1
        minos 14.0
          sdk 26.0
       ntools 1
         tool 3
      version 1221.4
Load command 11
          cmd LC_SOURCE_VERSION
      version 9999.1
"""
        self.assertEqual(release.deployment_targets(load), ['14.0'])

    def test_legacy_minimum_os_command(self):
        self.assertEqual(release.deployment_targets('Load command 1\n cmd LC_VERSION_MIN_MACOSX\n version 10.13\n sdk 14.4\n'), ['10.13'])

    def test_metadata_and_exact_notes(self):
        self.assertEqual(release.metadata(), ('1.2.3', '12'))
        self.assertEqual(release.notes('1.2.3'), '- A real change.\n')

    @patch('time.sleep')
    def test_readback_stops_on_persistent_or_unexpected_content(self, sleep):
        for sha, attempts in [('old', 5), ('other', 1)]:
            read = Mock(return_value={'sha': sha, 'content': base64.b64encode(b'wrong')})
            with self.assertRaisesRegex(ValueError, 'appcast.xml readback mismatch'):
                release.verify_write(read, 'old', b'expected', 'appcast.xml')
            self.assertEqual(read.call_count, attempts)
        self.assertEqual(sleep.call_count, 4)

    def test_homebrew_recovery_requires_main_and_version_tag(self):
        for ref, tag in [('refs/heads/topic', 'v1.2.3'), ('refs/heads/main', 'v1.2.3~1')]:
            with patch.dict(os.environ, GITHUB_REF=ref, HOMEBREW_RECOVERY_TAG=tag), self.assertRaises(ValueError):
                release.recover_homebrew()

    def test_homebrew_recovery_verifies_published_assets_and_signature(self):
        feed = self.root / 'appcast.xml'
        archive = self.root / 'release-assets/BlackBar-1.2.3.zip'
        archive.parent.mkdir()
        archive.write_bytes(b'zip')
        feed.write_text(f'<rss xmlns:sparkle="{release.SPARKLE}"><channel><item>'
                        '<sparkle:version>12</sparkle:version><sparkle:shortVersionString>1.2.3</sparkle:shortVersionString>'
                        f'<enclosure url="https://github.com/{release.CONFIG["repository"]}/releases/download/v1.2.3/{archive.name}" '
                        'sparkle:edSignature="c2ln"/></item></channel></rss>')
        assets = [dict(name=p.name, digest='sha256:' + hashlib.sha256(p.read_bytes()).hexdigest()) for p in (feed, archive)]
        latest = dict(tag_name='v1.2.3', draft=False, prerelease=False, assets=assets)
        current = {'content': base64.b64encode(feed.read_bytes())}
        with ExitStack() as stack:
            tagged = (self.root / 'version.env').read_text()
            (self.root / 'version.env').write_text('MARKETING_VERSION=1.2.4\nBUILD_NUMBER=13\n')
            stack.enter_context(patch.dict(os.environ, GITHUB_REF='refs/heads/main', HOMEBREW_RECOVERY_TAG='v1.2.3'))
            git = stack.enter_context(patch.object(release, 'run', side_effect=['a' * 40, tagged] * 4))
            ci = stack.enter_context(patch.object(release, 'require_ci'))
            api = stack.enter_context(patch.object(release, 'api', side_effect=[latest, current] * 4))
            run = stack.enter_context(patch.object(release.subprocess, 'run'))
            release.recover_homebrew()
            git.assert_called_with('git', 'show', 'a' * 40 + ':version.env')
            api.assert_called_with(f'repos/{release.CONFIG["repository"]}/contents/appcast.xml?ref=main')
            ci.assert_called_once_with('a' * 40)
            self.assertIn('verify-tag', run.call_args_list[1].args[0])
            self.assertEqual(run.call_args.args[0][:3], ['openssl', 'pkeyutl', '-verify'])
            self.assertTrue(run.call_args.kwargs['check'])
            archive.write_bytes(b'tampered')
            with self.assertRaisesRegex(ValueError, 'differs'):
                release.recover_homebrew()
            archive.write_bytes(b'zip')
            current['content'] = base64.b64encode(feed.read_bytes().replace(b'1.2.3', b'1.2.2'))
            with self.assertRaisesRegex(ValueError, 'Published feed'):
                release.recover_homebrew()
            latest['draft'] = True
            with self.assertRaisesRegex(ValueError, 'latest public'):
                release.recover_homebrew()

    def test_undated_changelog_is_rejected(self):
        (self.root / 'CHANGELOG.md').write_text('## 1.2.3 - Unreleased\n\n- Change.\n')
        with self.assertRaises(AssertionError):
            release.notes('1.2.3')

    def test_duplicate_release_section_is_rejected(self):
        path = self.root / 'CHANGELOG.md'
        path.write_text(path.read_text() * 2)
        with self.assertRaises(AssertionError):
            release.notes('1.2.3')

    def test_invalid_version_is_rejected(self):
        (self.root / 'version.env').write_text('MARKETING_VERSION=1.2\nBUILD_NUMBER=1\n')
        with self.assertRaises(AssertionError):
            release.metadata()

    def test_cross_platform_version_drift_is_rejected(self):
        release.CONFIG['app'] = 'Nameplate'
        path = self.root / 'linux/nameplate'
        path.mkdir(parents=True)
        (path / 'Cargo.toml').write_text('version = "1.2.2"\n')
        with self.assertRaisesRegex(AssertionError, 'version mismatch'):
            release.metadata()

    def test_dry_run_cannot_publish(self):
        with patch.dict(os.environ, DRY_RUN='true'), patch.object(release, 'api') as api:
            with self.assertRaises(AssertionError):
                release.publish()
            api.assert_not_called()

    def test_api_auth_failure_is_not_absence(self):
        with patch.object(release, 'api', side_effect=RuntimeError('HTTP 403')):
            with self.assertRaisesRegex(RuntimeError, 'HTTP 403'):
                release.require_absent('v1.2.3')

    def test_existing_draft_is_rejected(self):
        with patch.object(release, 'api', return_value=[{'tag_name': 'v1.2.3', 'draft': True}]):
            with self.assertRaisesRegex(AssertionError, 'already has'):
                release.require_absent('v1.2.3')

    def test_ci_must_be_exact_main_push_and_latest_attempt(self):
        sha = 'a' * 40
        old = dict(id=1, head_sha=sha, event='push', head_branch='main', run_number=1, run_attempt=1, status='completed', conclusion='success')
        rerun = dict(old, id=2, run_attempt=2, conclusion='failure')
        other = dict(old, head_sha='b' * 40)
        pr = dict(old, event='pull_request')
        for runs in [[other], [pr], [old, rerun]]:
            with self.subTest(runs=runs), patch.object(release, 'api', return_value={'workflow_runs': runs}):
                with self.assertRaises(AssertionError):
                    release.require_ci(sha)
        with patch.object(release, 'api', return_value={'workflow_runs': [old]}):
            self.assertEqual(release.require_ci(sha), 1)

    def test_checksum_covers_every_asset_but_itself(self):
        (self.root / 'app.zip').write_bytes(b'app')
        (self.root / 'SHA256SUMS').write_text('old')
        sums = release.checksums(self.root)
        self.assertIn('app.zip', sums)
        self.assertNotIn('SHA256SUMS', sums)
        (self.root / 'app.zip').write_bytes(b'tampered')
        self.assertNotEqual(sums, release.checksums(self.root))


if __name__ == '__main__':
    unittest.main()
