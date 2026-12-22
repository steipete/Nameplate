import base64
from contextlib import ExitStack
import hashlib
import io
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

import homebrew

VERSION = '1.10.0'
ZIP_SHA = hashlib.sha256(b'verified zip').hexdigest()


def cask(version='1.9.0', digest='a' * 64):
    return (f'  version "{version}"\n  sha256 "{digest}"\n'
            '  url "https://github.com/steipete/Nameplate/releases/download/v#{version}/Nameplate-#{version}.zip"\n'
            '  depends_on arch: :arm64\n')


def blob(text, sha='old'):
    return io.BytesIO(json.dumps({'sha': sha, 'content': base64.b64encode(text.encode()).decode()}).encode())


def failure(code):
    return HTTPError('https://api.github.com/', code, 'API error', {}, io.BytesIO())


def formula(version='1.9.0', digest='b' * 64):
    return f'  url "https://github.com/steipete/Nameplate/archive/refs/tags/v{version}.tar.gz"\n  sha256 "{digest}"\n'


TAP = 'https://api.github.com/repos/steipete/homebrew-tap/contents/'
CASK = TAP + 'Casks/nameplate.rb'
FORMULA = TAP + 'Formula/nameplate.rb'
CURRENT_CASK = cask(VERSION, ZIP_SHA)
CURRENT_FORMULA = formula(VERSION, hashlib.sha256(b'source').hexdigest())


class HomebrewTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.dict(os.environ, DRY_RUN='false', GH_TOKEN=''))
        stack.enter_context(patch.object(homebrew, 'metadata', return_value=(VERSION, '12')))
        self.archive = stack.enter_context(patch.object(Path, 'read_bytes', autospec=True, return_value=b'verified zip'))
        self.http = stack.enter_context(patch('urllib.request.urlopen'))

    def test_update_and_readback_of_both_files(self):
        self.http.side_effect = [io.BytesIO(b'source'), blob(cask(), 'zip'), blob(formula(), 'tar'),
                                 io.BytesIO(b'{}'), blob(CURRENT_CASK), io.BytesIO(b'{}'), blob(CURRENT_FORMULA)]
        homebrew.main()
        self.archive.assert_called_once_with(Path('release-assets/Nameplate-1.10.0.zip'))
        download, *requests = [call.args[0] for call in self.http.call_args_list]
        self.assertEqual(download, 'https://github.com/steipete/Nameplate/archive/refs/tags/v1.10.0.tar.gz')
        self.assertEqual([(r.method, r.full_url) for r in requests],
                         [('GET', CASK + '?ref=main'), ('GET', FORMULA + '?ref=main'),
                          ('PUT', CASK), ('GET', CASK + '?ref=main'),
                          ('PUT', FORMULA), ('GET', FORMULA + '?ref=main')])
        for request, sha, expected in [(requests[2], 'zip', CURRENT_CASK), (requests[4], 'tar', CURRENT_FORMULA)]:
            data = json.loads(request.data)
            self.assertEqual((data['branch'], data['sha']), ('main', sha))
            self.assertEqual(base64.b64decode(data['content']).decode(), expected)

    def test_already_current(self):
        self.http.side_effect = [io.BytesIO(b'source'), blob(CURRENT_CASK), blob(CURRENT_FORMULA)]
        homebrew.main()
        self.assertEqual(self.http.call_count, 3)

    def test_recovery_uses_verified_tag_after_main_advances(self):
        self.http.side_effect = [io.BytesIO(b'source'), blob(CURRENT_CASK), blob(CURRENT_FORMULA)]
        with patch.dict(os.environ, HOMEBREW_RECOVERY_TAG='v' + VERSION), patch.object(homebrew, 'metadata') as main:
            homebrew.main()
        main.assert_not_called()
        self.archive.assert_called_once_with(Path('release-assets/Nameplate-1.10.0.zip'))
        self.assertEqual(self.http.call_args_list[0].args[0], homebrew.SOURCE_URL + VERSION + '.tar.gz')

    def test_stale_formula_retries_without_recommitting_cask(self):
        extra = '  license "MIT"\n'
        self.http.side_effect = [io.BytesIO(b'source'), blob(cask()), blob(formula()),
                                 io.BytesIO(b'{}'), blob(CURRENT_CASK), failure(409),
                                 blob(CURRENT_CASK), blob(formula(VERSION) + extra, 'fresh'),
                                 io.BytesIO(b'{}'), blob(CURRENT_FORMULA + extra)]
        homebrew.main()
        retry = self.http.call_args_list[-2].args[0]
        self.assertEqual(retry.full_url, FORMULA)
        data = json.loads(retry.data)
        self.assertEqual(data['sha'], 'fresh')
        self.assertEqual(base64.b64decode(data['content']).decode(), CURRENT_FORMULA + extra)

    def test_refuses_downgrade_of_either_file(self):
        for old, other in [(cask('1.11.0'), formula()), (cask(), formula('1.11.0'))]:
            with self.subTest(old=old):
                self.http.side_effect = [io.BytesIO(b'source'), blob(old), blob(other)]
                with self.assertRaisesRegex(ValueError, 'downgrade'):
                    homebrew.main()

    def test_newer_cask_wins_conflict(self):
        self.http.side_effect = [io.BytesIO(b'source'), blob(cask()), blob(formula()), failure(409), blob(cask('2.0.0'))]
        with self.assertRaisesRegex(ValueError, 'downgrade'):
            homebrew.main()

    def test_conflicts_are_bounded_and_other_errors_propagate(self):
        for code, attempts in [(409, 3), (403, 1)]:
            with self.subTest(code=code):
                self.http.reset_mock()
                replies = [reply for _ in range(attempts) for reply in (blob(cask()), blob(formula()), failure(code))]
                self.http.side_effect = [io.BytesIO(b'source'), *replies]
                with self.assertRaises(HTTPError) as raised:
                    homebrew.main()
                self.assertEqual(raised.exception.code, code)
                self.assertEqual(self.http.call_count, 1 + attempts * 3)

    def test_unexpected_layout_never_writes(self):
        for old, other in [(cask('latest'), formula()), (cask() + '  sha256 :no_check\n', formula()),
                           (cask(), formula() + '  version "1.9.0"\n'),
                           (cask(), formula() + '    sha256 :no_check\n'),
                           (cask(), formula().replace('tags/', 'heads/')), (cask(), formula(digest='bad'))]:
            with self.subTest(old=old, other=other):
                self.http.side_effect = [io.BytesIO(b'source'), blob(old), blob(other)]
                with self.assertRaisesRegex(ValueError, 'layout'):
                    homebrew.main()

    def test_rejects_pinned_cask_download(self):
        pinned = cask().replace('#{version}', '1.9.0')
        self.http.side_effect = [io.BytesIO(b'source'), blob(pinned)]
        with self.assertRaisesRegex(ValueError, 'url layout'):
            homebrew.main()

    def test_readback_mismatch_fails(self):
        self.http.side_effect = [io.BytesIO(b'source'), blob(cask()), blob(formula()), io.BytesIO(b'{}'), blob(cask('1.11.0'), 'other')]
        with self.assertRaisesRegex(ValueError, 'readback'):
            homebrew.main()

    @patch('release.time.sleep')
    def test_stale_cask_readback_retries_only_the_read(self, sleep):
        self.http.side_effect = [io.BytesIO(b'source'), blob(cask()), blob(CURRENT_FORMULA),
                                 io.BytesIO(b'{}'), blob(cask()), blob(CURRENT_CASK, 'new')]
        homebrew.main()
        sleep.assert_called_once_with(1)
        self.assertEqual([call.args[0].method for call in self.http.call_args_list[1:]],
                         ['GET', 'GET', 'PUT', 'GET', 'GET'])

    def test_dry_run_is_offline(self):
        with patch.dict(os.environ, DRY_RUN='true'), self.assertRaisesRegex(ValueError, 'dry run'):
            homebrew.main()
        self.http.assert_not_called()
