"""Synthetic integration refusals; no device, signing, publication or network."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from test_mouse662_android_contract import P, E, pin_value
import test_mouse662_android_playback as fixtures


NS = 'http://schemas.android.com/apk/res/android'
MEDIA_NAME = 'black.mouse.home.media.MediaPlaybackService'
MEDIA_PROOF = 'home62-media-playback.json'
SHORTS_PROOF = 'home62-shorts-viewport.json'
LOGS = {
    'media-playback-instrumentation.txt': ('HomeMediaPlaybackNativeTest', 'actualGeckoAudioSurvivesBackgroundTransitions'),
    'shorts-viewport-instrumentation.txt': ('HomeShortsViewportNativeTest', 'dynamicFullHeightVideoAndNativeSnapControls'),
}


def component(kind, name, foreground=None):
    result = (f'    E: {kind} (line=1)\n'
              f'      A: {NS}:name(0x01010003)="{name}"\n'
              f'      A: {NS}:exported(0x01010010)=(type 0x12)0x0\n')
    if foreground is not None:
        result += f'      A: {NS}:foregroundServiceType(0x01010599)=(type 0x11)0x{foreground:x}\n'
    return result


def permission(name):
    return ('  E: uses-permission (line=1)\n'
            f'    A: {NS}:name(0x01010003)="android.permission.{name}"\n')


def manifest():
    return (f'N: android={NS}\nE: manifest (line=1)\n' +
            ''.join(permission(name) for name in ('FOREGROUND_SERVICE', 'FOREGROUND_SERVICE_MEDIA_PLAYBACK', 'WAKE_LOCK')) +
            '  E: application (line=1)\n' +
            component('activity', 'black.mouse.home.tv.TvActivity') +
            component('activity', 'black.mouse.home.flash.FlashActivity') +
            component('service', 'black.mouse.home.flash.FlashService', 1) +
            component('service', MEDIA_NAME, 2))


class ReleaseMediaManifest(unittest.TestCase):
    def test_actual_manifest_entrypoint_requires_both_retained_features_and_media(self):
        P.validate_tv_manifest(manifest())
        with self.assertRaises(ValueError):
            P.validate_tv_manifest(manifest().replace(component('service', MEDIA_NAME, 2), ''))

    def test_missing_duplicate_or_nested_media_permission_is_refused(self):
        for name in ('FOREGROUND_SERVICE', 'FOREGROUND_SERVICE_MEDIA_PLAYBACK', 'WAKE_LOCK'):
            line = permission(name)
            nested = manifest().replace(line, '') + '    E: meta-data (line=1)\n' + ''.join(
                '    ' + row + '\n' for row in line.splitlines())
            for value in (manifest().replace(line, ''), manifest().replace(line, line + line), nested):
                with self.subTest(permission=name, value=value), self.assertRaises(ValueError):
                    P.validate_tv_manifest(value)

    def test_exported_wrong_type_and_intent_filter_media_service_are_refused(self):
        original = component('service', MEDIA_NAME, 2)
        for replacement in (original.replace('(type 0x12)0x0', '(type 0x12)0xffffffff'),
                            component('service', MEDIA_NAME, 1), component('service', MEDIA_NAME, 3),
                            original + '      E: intent-filter (line=1)\n'):
            with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                P.validate_tv_manifest(manifest().replace(original, replacement))

    def test_metadata_or_duplicate_service_cannot_supply_a_media_component(self):
        original = component('service', MEDIA_NAME, 2)
        for replacement in (original.replace('E: service', 'E: meta-data'), original + original,
                            '    E: meta-data (line=1)\n' + ''.join('  ' + row + '\n' for row in original.splitlines())):
            with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                P.validate_tv_manifest(manifest().replace(original, replacement))

    def test_retired_phone_control_and_flash_datasync_checks_are_not_replaced(self):
        for replacement in (manifest() + component('service', 'black.mouse.home.port.PortService'),
                            manifest().replace(component('service', 'black.mouse.home.flash.FlashService', 1),
                                               component('service', 'black.mouse.home.flash.FlashService', 2)),
                            manifest().replace(component('activity', 'black.mouse.home.tv.TvActivity'), '')):
            with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                P.validate_tv_manifest(replacement)


class ReleasePlaybackBindings(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.native = self.root / 'screens/home54-evidence'
        self.native.mkdir(parents=True)
        self.receipt = {'backgroundMediaFixtureVerified': True, 'shortsViewportFixtureVerified': True,
                        'mediaVisibilityRetentionVerified': True, 'mediaAudioFocusVerified': True,
                        'mediaLongLockedPlaybackVerified': True, 'mediaLockedPlaybackObservationMs': 360000,
                        'mediaInAppPlayerVerified': True, 'mediaSourceReturnVerified': True,
                        'mediaNotificationSourceReturnVerified': True, 'mediaStaleSourceIntentRefused': True,
                        'mediaPlayerFooterClearanceVerified': True, 'mediaInAppSeekVerified': True}
        self.media = fixtures.media_proof()
        self.shorts, self.images = fixtures.shorts_proof()
        self.write_proof(MEDIA_PROOF, self.media, 'mediaPlaybackEvidenceSha256')
        self.write_proof(SHORTS_PROOF, self.shorts, 'shortsViewportEvidenceSha256')
        self.player_files = fixtures.media_capture_files()
        player_captures = []
        for name, raw in self.player_files.items():
            (self.root / name).write_bytes(raw)
            (self.native / name).write_bytes(raw)
            player_captures.append({'file': name, 'size': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
        self.receipt['mediaPlayerCaptures'] = player_captures
        captures = []
        for name, raw in self.images.items():
            (self.root / name).write_bytes(raw)
            (self.native / name).write_bytes(raw)
            captures.append({'file': name, 'size': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()})
        self.receipt['shortsViewportScreenshots'] = captures
        for name, (class_name, method) in LOGS.items():
            (self.root / name).write_text('INSTRUMENTATION_STATUS: class=black.mouse.home.' + class_name + '\n'
                'INSTRUMENTATION_STATUS: test=' + method + '\nINSTRUMENTATION_CODE: -1\nOK (1 test)\n')

    def write_proof(self, name, value, digest_key):
        raw = json.dumps(value, sort_keys=True).encode()
        (self.root / name).write_bytes(raw)
        (self.native / name).write_bytes(raw)
        self.receipt[digest_key] = hashlib.sha256(raw).hexdigest()

    def review(self):
        return E.verify_playback(self.root, P.read_json, self.receipt, P.glass_helper())

    def test_complete_bound_source_observations_replay_original_readers(self):
        self.assertEqual(self.review(), {'backgroundMediaFixtureVerified': True, 'shortsViewportFixtureVerified': True,
                                        'mediaLongLockedPlaybackVerified': True, 'mediaLockedPlaybackObservationMs': 360000,
                                        'mediaInAppPlayerVerified': True, 'mediaSourceReturnVerified': True,
                                        'mediaNotificationSourceReturnVerified': True, 'mediaStaleSourceIntentRefused': True,
                                        'mediaPlayerFooterClearanceVerified': True, 'mediaInAppSeekVerified': True,
                                        'mediaPlayerCaptures': self.receipt['mediaPlayerCaptures']})

    def test_new_player_gates_cannot_be_missing_or_receipt_only(self):
        for key in ('mediaInAppPlayerVerified', 'mediaSourceReturnVerified', 'mediaNotificationSourceReturnVerified',
                    'mediaStaleSourceIntentRefused', 'mediaPlayerFooterClearanceVerified', 'mediaInAppSeekVerified'):
            self.receipt[key] = False
            with self.subTest(key=key), self.assertRaises(ValueError): self.review()
            self.receipt[key] = True
        del self.media['playerUi']
        self.write_proof(MEDIA_PROOF, self.media, 'mediaPlaybackEvidenceSha256')
        with self.assertRaises(ValueError): self.review()

    def test_every_original_player_capture_must_match_both_copies_and_receipt(self):
        for name, raw in self.player_files.items():
            (self.native / name).write_bytes(raw + b'changed')
            with self.subTest(name=name), self.assertRaises(ValueError): self.review()
            (self.native / name).write_bytes(raw)
        self.receipt['mediaPlayerCaptures'][0]['sha256'] = '0' * 64
        with self.assertRaises(ValueError): self.review()

    def test_six_minute_lock_span_cannot_be_a_receipt_only_or_five_minute_claim(self):
        for value in (300000, 360001, True, None):
            self.receipt['mediaLockedPlaybackObservationMs'] = value
            with self.subTest(value=value), self.assertRaises(ValueError): self.review()
        self.receipt['mediaLockedPlaybackObservationMs'] = 360000
        self.media['longLockedPlayback']['samples'].pop()
        self.write_proof(MEDIA_PROOF, self.media, 'mediaPlaybackEvidenceSha256')
        with self.assertRaises(ValueError): self.review()

    def test_changed_host_native_proofs_or_receipt_digests_are_refused(self):
        for name, digest_key in ((MEDIA_PROOF, 'mediaPlaybackEvidenceSha256'),
                                 (SHORTS_PROOF, 'shortsViewportEvidenceSha256')):
            target = self.native / name
            original = target.read_bytes()
            target.write_bytes(original + b'\n')
            with self.subTest(name=name, mutation='native-copy'), self.assertRaises(ValueError): self.review()
            target.write_bytes(original)
            expected = self.receipt[digest_key]
            self.receipt[digest_key] = '0' * 64
            with self.subTest(name=name, mutation='receipt-digest'), self.assertRaises(ValueError): self.review()
            self.receipt[digest_key] = expected

    def test_pass_flags_do_not_replace_media_clock_or_moving_video_proof(self):
        original = copy.deepcopy(self.media)
        self.media['checkpoints'][-1]['after']['timeSeconds'] = self.media['checkpoints'][-1]['before']['timeSeconds']
        self.write_proof(MEDIA_PROOF, self.media, 'mediaPlaybackEvidenceSha256')
        with self.assertRaises(ValueError): self.review()
        self.write_proof(MEDIA_PROOF, original, 'mediaPlaybackEvidenceSha256')
        self.shorts['cases'][0]['advanced']['dom']['time'] = self.shorts['cases'][0]['first']['dom']['time']
        self.write_proof(SHORTS_PROOF, self.shorts, 'shortsViewportEvidenceSha256')
        with self.assertRaises(ValueError): self.review()

    def test_missing_native_png_and_forged_capture_ledger_are_refused(self):
        name = next(iter(self.images))
        target = self.native / name
        target.unlink()
        with self.assertRaises(ValueError): self.review()
        target.write_bytes(self.images[name] + b'changed')
        with self.assertRaises(ValueError): self.review()
        target.write_bytes(self.images[name])
        self.receipt['shortsViewportScreenshots'][0]['sha256'] = '0' * 64
        with self.assertRaises(ValueError): self.review()

    def test_unverified_stage_flags_and_unrelated_native_methods_are_refused(self):
        for key in ('backgroundMediaFixtureVerified', 'shortsViewportFixtureVerified',
                    'mediaVisibilityRetentionVerified', 'mediaAudioFocusVerified', 'mediaLongLockedPlaybackVerified'):
            self.receipt[key] = False
            with self.subTest(flag=key), self.assertRaises(ValueError): self.review()
            self.receipt[key] = True
        for name, (class_name, method) in LOGS.items():
            path = self.root / name
            original = path.read_text()
            for changed in (original.replace(class_name, 'UnrelatedNativeTest'),
                            original.replace(method, 'unrelatedPassingMethod'),
                            original + 'INSTRUMENTATION_STATUS: test=extraMethod\n'):
                path.write_text(changed)
                with self.subTest(log=name, changed=changed), self.assertRaises(ValueError): self.review()
            path.write_text(original)

    def test_missing_playback_transport_members_cannot_configure_an_executable_pin(self):
        members = set(LOGS) | {prefix + name for prefix in ('', 'screens/home54-evidence/')
                              for name in (MEDIA_PROOF, SHORTS_PROOF)} | {
            prefix + name for prefix in ('', 'screens/home54-evidence/') for name in self.images} | {
            'screens/home54-evidence/home62-media-' + frame + '.' + extension
            for frame in ('overview', 'finished') for extension in ('png', 'xml')}
        for name in members:
            value = pin_value()
            value['artifacts']['native']['files'].pop(name)
            path = self.root / 'synthetic-pin.json'
            P.write_json(path, value)
            with self.subTest(member=name), self.assertRaises(ValueError): P.configure(path, publication=False)


if __name__ == '__main__':
    unittest.main()
