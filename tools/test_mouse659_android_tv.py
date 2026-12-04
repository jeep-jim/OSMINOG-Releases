"""Fail-closed contracts for Android TV controls and isolated Home Port, never device evidence."""
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest


SPEC = importlib.util.spec_from_file_location('home59_tv_publisher_fixtures', Path(__file__).with_name('test_mouse659_android_publish.py'))
F = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(F)
P, E = F.M, F.E

MANIFEST = '''N: android=http://schemas.android.com/apk/res/android
  E: manifest (line=2)
    A: package="black.mouse.home" (Raw: "black.mouse.home")
    E: application (line=18)
      E: activity (line=60)
        A: android:name(0x01010003)="black.mouse.home.MainActivity" (Raw: "black.mouse.home.MainActivity")
        A: android:exported(0x01010010)=(type 0x12)0xffffffff
      E: activity (line=69)
        A: android:name(0x01010003)="black.mouse.home.tv.TvActivity" (Raw: "black.mouse.home.tv.TvActivity")
        A: android:exported(0x01010010)=(type 0x12)0x0
        A: android:launchMode(0x0101001d)=(type 0x10)0x1
      E: activity (line=70)
        A: android:name(0x01010003)="black.mouse.home.port.PortEntryActivity" (Raw: "black.mouse.home.port.PortEntryActivity")
        A: android:exported(0x01010010)=(type 0x12)0x0
      E: activity (line=71)
        A: android:name(0x01010003)="black.mouse.home.port.PortActivity" (Raw: "black.mouse.home.port.PortActivity")
        A: android:exported(0x01010010)=(type 0x12)0x0
      E: service (line=72)
        A: android:name(0x01010003)="black.mouse.home.port.PortService" (Raw: "black.mouse.home.port.PortService")
        A: android:exported(0x01010010)=(type 0x12)0x0
        A: android:foregroundServiceType(0x01010599)=0x00000001
      E: provider (line=73)
        A: android:name(0x01010003)="androidx.core.content.FileProvider" (Raw: "androidx.core.content.FileProvider")
        A: android:exported(0x01010010)=(type 0x12)0x0
'''


class TvAndHomePortReleaseBoundary(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='mouse59-tv-publisher-test-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def evidence(self):
        folder = self.root / 'tv'
        folder.mkdir(exist_ok=True)
        F.synthetic_tv_port(folder)
        return folder

    def test_disabled_draft_cannot_prepare_even_if_only_template_is_flipped(self):
        draft = json.loads(Path(__file__).with_name('mouse659-android-pin.json').read_text())
        # Synthetic disabled state remains testable after the real pin is reviewed.
        draft.update(template=True, enabled=False, readiness=False, source=None,
                     run=None, signedPreflight=None, macosPublished=None)
        path = self.root / 'draft.json'
        for flags in ({}, {'template': False}, {'template': False, 'enabled': True},
                      {'template': False, 'enabled': True, 'readiness': True}):
            value = {**draft, **flags}
            path.write_text(json.dumps(value))
            with self.subTest(flags=flags), self.assertRaises(ValueError):
                P.configure(path, publication=False)

    def test_exact_production58_bytes_and_feed_are_retained(self):
        draft = json.loads(Path(__file__).with_name('mouse659-android-pin.json').read_text())
        self.assertEqual(draft['upgradeBaseline'], P.upgrade_helper().BASELINE)
        baseline = draft['upgradeBaseline']
        self.assertEqual(baseline['version'], '6.0.58')
        self.assertEqual(baseline['versionCode'], 658)
        self.assertEqual(baseline['size'], 269978154)
        self.assertEqual(baseline['sha256'], '5e83ad176c2691957e305e25129efed28ee2a8d538c5f1284fa03f65964c3400')
        self.assertEqual(baseline['signerSha256'], P.SIGNER)
        self.assertEqual(draft['existingFeed']['gitBlobSha'], '7384a1f4b69d3b0f6fa78e165777a95264ee7752')
        self.assertEqual(draft['existingFeed']['size'], 1684)
        self.assertEqual(draft['existingFeed']['sha256'], '6a267e708cbfb2432b91ffacd7ea7d979b491731323a2557dc0998abbb069d03')

    def test_source_pin_requires_manifest_and_every_tv_raw_member(self):
        valid = F.pin_value()
        valid.update(macosPublished=None, signedPreflight=None)
        path = self.root / 'pin.json'
        path.write_text(json.dumps(valid))
        self.assertEqual(P.configure(path, publication=False), valid)
        for kind, member in [('unsigned', 'manifest.txt')] + [('native', name) for name in sorted(P.TV59_FILES)]:
            changed = copy.deepcopy(valid)
            changed['artifacts'][kind]['files'].pop(member)
            path.write_text(json.dumps(changed))
            with self.subTest(member=member), self.assertRaises(ValueError):
                P.configure(path, publication=False)

    def test_actual_manifest_requires_non_exported_tv_activity(self):
        P.validate_tv_manifest(MANIFEST)
        for report in ('', ' ' * (512 * 1024 + 1),
                       MANIFEST.replace('black.mouse.home.tv.TvActivity', 'black.mouse.home.tv.OtherActivity'),
                       MANIFEST.replace('=(type 0x12)0x0', '=(type 0x12)0xffffffff'),
                       MANIFEST.replace('        A: android:exported(0x01010010)=(type 0x12)0x0\n', ''),
                       MANIFEST + MANIFEST, MANIFEST.replace('E: activity (line=69)', 'E: service (line=69)')):
            with self.subTest(report=report[:120]), self.assertRaises(ValueError):
                P.validate_tv_manifest(report)

    def test_nested_metadata_cannot_impersonate_tv_activity_or_exported_flag(self):
        disguised = MANIFEST.replace('      E: activity (line=69)\n',
            '      E: activity (line=69)\n        A: android:name(0x01010003)="black.mouse.home.OtherActivity"\n'
            '        E: meta-data (line=70)\n').replace(
            '        A: android:name(0x01010003)="black.mouse.home.tv.TvActivity"',
            '          A: android:name(0x01010003)="black.mouse.home.tv.TvActivity"')
        with self.assertRaises(ValueError): P.validate_tv_manifest(disguised)
        nested_export = MANIFEST.replace(
            '        A: android:exported(0x01010010)=(type 0x12)0x0\n',
            '        E: meta-data (line=70)\n          A: android:exported(0x01010010)=(type 0x12)0x0\n')
        with self.assertRaises(ValueError): P.validate_tv_manifest(nested_export)

    def test_aapt2_expanded_namespace_is_exact_and_still_requires_unexported_controller(self):
        namespace = 'http://schemas.android.com/apk/res/android'
        # Observed aapt2 Source5 format uses expanded namespace names and
        # literal booleans. These are synthetic parser cases, not APK evidence.
        report = MANIFEST.replace('A: android:', 'A: ' + namespace + ':').replace(
            '=(type 0x12)0x0', '=false').replace('=(type 0x12)0xffffffff', '=true')
        P.validate_tv_manifest(report)
        for changed in (
                report.replace(namespace, 'http://unrelated.invalid/android'),
                report.replace('N: android=' + namespace, 'N: android=http://unrelated.invalid/android'),
                report.replace(':exported(0x01010010)=false', ':exported(0x01010010)=true'),
                report.replace(':exported(0x01010010)=false', ':exported(0x01010010)=falseExtra'),
                report + MANIFEST):
            with self.subTest(report=changed[:120]), self.assertRaises(ValueError):
                P.validate_tv_manifest(changed)

    def test_retired_phone_control_cannot_hide_in_signed_manifest(self):
        for name in ('PortActivity', 'PortService', 'PortAccessibility', 'PortNotifications', 'mouse-port',
                     'android.permission.FOREGROUND_SERVICE_MEDIA_PROJECTION',
                     'android.permission.FOREGROUND_SERVICE_CONNECTED_DEVICE', 'android.permission.READ_PHONE_STATE',
                     'android.permission.BIND_ACCESSIBILITY_SERVICE', 'android.permission.BIND_NOTIFICATION_LISTENER_SERVICE'):
            report = MANIFEST + '    E: uses-permission (line=99)\n      A: android:name="' + name + '"\n'
            with self.subTest(name=name), self.assertRaises(ValueError): P.validate_tv_manifest(report)

    def test_exact_three_home_port_components_are_required_without_aliases_or_extra_entries(self):
        P.validate_tv_manifest(MANIFEST)
        for name in ('PortEntryActivity', 'PortActivity', 'PortService'):
            for report in (MANIFEST.replace('black.mouse.home.port.' + name, 'black.mouse.home.other.' + name),
                           MANIFEST.replace('black.mouse.home.port.' + name, 'black.mouse.home.port.Other' + name)):
                with self.subTest(name=name), self.assertRaises(ValueError): P.validate_tv_manifest(report)
        for kind in ('activity', 'activity-alias', 'service', 'receiver', 'provider'):
            report = MANIFEST + '      E: ' + kind + ' (line=99)\n        A: android:name="black.mouse.home.port.Extra"\n        A: android:exported=false\n'
            with self.subTest(kind=kind), self.assertRaises(ValueError): P.validate_tv_manifest(report)
        for target in ('black.mouse.home.port.PortEntryActivity', 'black.mouse.home.port.PortActivity', 'black.mouse.home.tv.TvActivity'):
            report = MANIFEST + '      E: activity-alias (line=99)\n        A: android:name="black.mouse.home.ExternalAlias"\n        A: android:targetActivity="' + target + '"\n        A: android:exported=true\n'
            with self.subTest(target=target), self.assertRaises(ValueError): P.validate_tv_manifest(report)
        for old, new in (('E: activity (line=70)', 'E: service (line=70)'), ('E: activity (line=71)', 'E: activity-alias (line=71)'), ('E: service (line=72)', 'E: activity (line=72)')):
            with self.subTest(kind=new), self.assertRaises(ValueError): P.validate_tv_manifest(MANIFEST.replace(old, new))

    def test_home_port_export_filters_service_mask_and_nested_attributes_fail_closed(self):
        for start in ('      E: activity (line=70)\n', '      E: activity (line=71)\n', '      E: service (line=72)\n'):
            before, block = MANIFEST.split(start, 1)
            for export in ('true', '(type 0x12)0xffffffff', 'falseExtra'):
                report = before + start + block.replace('=(type 0x12)0x0', '=' + export, 1)
                with self.subTest(start=start, export=export), self.assertRaises(ValueError): P.validate_tv_manifest(report)
            report = before + start + block.replace('        A: android:exported(0x01010010)=(type 0x12)0x0\n', '', 1)
            with self.assertRaises(ValueError): P.validate_tv_manifest(report)
            report = before + start + block.replace('        A: android:exported(0x01010010)=(type 0x12)0x0\n',
                '        A: android:exported(0x01010010)=(type 0x12)0x0\n        E: intent-filter (line=90)\n', 1)
            with self.assertRaises(ValueError): P.validate_tv_manifest(report)
        for value in ('0x0', '0x2', '0x3', '0x00000041', '0x1Extra', 'dataSync|mediaProjection'):
            with self.subTest(mask=value), self.assertRaises(ValueError): P.validate_tv_manifest(MANIFEST.replace('=0x00000001', '=' + value))
        for report in (MANIFEST.replace('        A: android:foregroundServiceType(0x01010599)=0x00000001\n', ''),
                       MANIFEST.replace('        A: android:foregroundServiceType(0x01010599)=0x00000001\n', '        E: meta-data (line=90)\n          A: android:foregroundServiceType(0x01010599)=0x00000001\n'),
                       MANIFEST.replace('        A: android:foregroundServiceType(0x01010599)=0x00000001\n', '        A: android:foregroundServiceType(0x01010599)=0x00000001\n        A: android:foregroundServiceType(0x01010599)=0x00000001\n'),
                       MANIFEST.replace('      E: activity (line=70)\n', '      E: meta-data (line=80)\n        E: activity (line=70)\n').replace('        A: android:name(0x01010003)="black.mouse.home.port.PortEntryActivity"', '          A: android:name(0x01010003)="black.mouse.home.port.PortEntryActivity"')):
            with self.assertRaises(ValueError): P.validate_tv_manifest(report)
        P.validate_tv_manifest(MANIFEST.replace('=0x00000001', '=(type 0x11)0x1'))

    def test_tv_fixture_must_prove_single_url_no_stop_and_real_reconnect(self):
        directory = self.evidence()
        self.assertEqual(E.verify_tv_port(directory, E.DEBUG_PACKAGE),
                         {'oldPhonePortRetired': True, 'tvSenderNativeFixtureVerified': True, 'physicalTvVerified': False})
        cases = {
            'home59-tv-retired-phone': ('oldPhoneServicesAbsent', 'oldPhonePermissionsAbsent', 'tvEntryVisible'),
            'home59-tv-phone-control': ('realEncryptedSocket', 'localReceiverFixture', 'explicitUrlCommands',
                                       'dpadOkReceived', 'phoneScreenOffDisconnect', 'wakeReconnectedWithoutNewApproval',
                                       'automaticPlaybackStopSent'),
            'home59-tv-one-click': ('rememberedPairUsed', 'requestedUrlCount', 'oldPhoneQrRejected', 'disconnectStoppedOnlyControl'),
        }
        for stem, keys in cases.items():
            path = directory / (stem + '.json')
            original = json.loads(path.read_text())
            for key in keys:
                for replacement in (None, 'true', 2):
                    value = {**original, key: replacement}
                    path.write_text(json.dumps(value))
                    with self.subTest(stem=stem, key=key, replacement=replacement), self.assertRaises(ValueError):
                        E.verify_tv_port(directory, E.DEBUG_PACKAGE)
                path.write_text(json.dumps(original))

    def test_tv_fixture_cannot_claim_physical_success_or_duplicate_json_fields(self):
        directory = self.evidence()
        path = directory / 'home59-tv-phone-control.json'
        original = json.loads(path.read_text())
        for key, value in (('fixture', False), ('physicalTvVerified', True), ('physicalPhoneVerified', True),
                           ('physicalTvVerified', 0), ('explicitUrlCommands', True)):
            path.write_text(json.dumps({**original, key: value}))
            with self.subTest(key=key, value=value), self.assertRaises(ValueError): E.verify_tv_port(directory, E.DEBUG_PACKAGE)
        path.write_text(json.dumps(original)[:-1] + ', "explicitUrlCommands": 1}')
        with self.assertRaises(ValueError): E.verify_tv_port(directory, E.DEBUG_PACKAGE)

    def test_native_hierarchy_and_screenshot_are_required_and_pair_material_is_refused(self):
        directory = self.evidence()
        xml = directory / 'home59-tv-phone-control.xml'
        original = xml.read_text()
        for raw in (original.replace(E.DEBUG_PACKAGE, 'other.package'), original.replace('tv_port', 'ordinary_browser'),
                    original.replace('tv_port', 'tv_port mouse-tv://pair?token=private'),
                    original.replace('</hierarchy>', '<node text="mouse-tv://pair?token=private" /></hierarchy>'),
                    '<hierarchy />'):
            xml.write_text(raw)
            with self.subTest(raw=raw[:100]), self.assertRaises(ValueError): E.verify_tv_port(directory, E.DEBUG_PACKAGE)
        xml.write_text(original)
        png = directory / 'home59-tv-phone-control.png'
        png.write_bytes(b'fake screenshot')
        with self.assertRaises(ValueError): E.verify_tv_port(directory, E.DEBUG_PACKAGE)

    def test_pass_count_cannot_substitute_for_exact_installed_tv_tests(self):
        pin, folder, receipt = F.PublicationRefusals.native(self)
        P.validate_native(pin, folder)
        log = folder / 'tv-port-instrumentation.txt'
        original = log.read_text()
        for raw in ('OK (3 tests)\n', original.replace('savedPairOpensRequestedLinkOnceAndInvalidQrNeverConnects', 'unrelatedTest'),
                    original + 'INSTRUMENTATION_STATUS: test=additionalUnexpectedTest\n'):
            log.write_text(raw)
            with self.subTest(raw=raw[:100]), self.assertRaises(ValueError): P.validate_native(pin, folder)
        log.write_text(original)
        for key, value in (('oldPhonePortRetired', False), ('tvSenderNativeFixtureVerified', False), ('physicalTvVerified', True)):
            (folder / 'receipt.json').write_text(json.dumps({**receipt, key: value}))
            with self.subTest(key=key), self.assertRaises(ValueError): P.validate_native(pin, folder)


if __name__ == '__main__':
    unittest.main()
