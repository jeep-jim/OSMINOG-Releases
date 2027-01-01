"""Reject ambiguous UI, substituted feeds and host-side candidate installation."""
import copy
import importlib.util
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

spec = importlib.util.spec_from_file_location('public_test_button', Path(__file__).with_name('mouse803-android-test-button.py'))
button = importlib.util.module_from_spec(spec)
spec.loader.exec_module(button)


def node(parent, **attributes):
    values = {'package': button.PACKAGE, 'enabled': 'true', 'bounds': '[0,0][400,100]',
              'class': 'android.widget.Button'}
    values.update(attributes)
    return ET.SubElement(parent, 'node', values)


def app_tree(name='update_install', qualified=False):
    root = ET.Element('hierarchy')
    item = node(root, **{'resource-id': (button.PACKAGE + ':id/' if qualified else '') + name})
    return root, item


def ready_tree(message='Allow updates from Mouse in Android settings, then tap Install.'):
    # Original update-ready.xml from run48329598055/1, artifact16298039419.
    tree = ET.Element('hierarchy')
    viewport = node(tree, scrollable='true', bounds='[0,100][1080,2400]')
    status = node(viewport, text=message, **{'resource-id': 'update_status',
                  'class': 'android.widget.TextView', 'bounds': '[42,2032][1038,2074]'})
    action = node(viewport, clickable='true', **{'resource-id': 'update_install',
                  'class': 'android.view.View', 'bounds': '[42,2096][1038,2222]'})
    return tree, status, action


def settings_tree(label='Mouse'):
    root = ET.Element('hierarchy')
    node(root, package='com.android.settings', text='Install unknown apps')
    node(root, package='com.android.settings', text=label)
    toggle = node(root, package='com.android.settings', **{'class': 'android.view.View', 'checkable': 'true',
                  'clickable': 'true', 'checked': 'false', 'bounds': '[0,200][600,400]'})
    node(toggle, package='com.android.settings', text='Allow from this source', bounds='[10,210][590,300]')
    return root, toggle


def installer_tree(label='Mouse', prompt='Do you want to update this app?'):
    root = ET.Element('hierarchy')
    package = 'com.android.packageinstaller'
    node(root, package=package, text=label)
    node(root, package=package, text=prompt)
    action = node(root, package=package, text='Update', **{'resource-id': 'android:id/button1'})
    return root, action


def pin_and_feed():
    candidate = {'size': 270000000, 'sha256': 'b' * 64}
    pin = {'source': 'a' * 40, 'run': 12345, 'attempt': 1, 'changes': ['Тестовая версия Mouse.', 'Обновление страницы жестом вниз.'],
           'signedPreflight': {'artifact': {'files': {'release/' + button.APK: candidate}}}}
    feed = {'schema': 1, 'platform': 'android', 'arch': 'universal', 'applicationId': button.PACKAGE,
            'versionCode': 803, 'version': '6.0.203', 'url': button.APK_URL, 'size': candidate['size'],
            'digest': 'sha256:' + candidate['sha256'], 'signerSha256': button.SIGNER,
            'source': pin['source'], 'sourceRun': pin['run'], 'sourceAttempt': pin['attempt'],
            'prerelease': True, 'releaseMode': 'test', 'customEngine': True, 'productionQualified': False,
            'physicalPhoneVerified': False, 'fullAcceptance': False, 'notes': '\n'.join(pin['changes']),
            'minSdk': 26, 'targetSdk': 35}
    return pin, feed, candidate


class RealUiSelectors(unittest.TestCase):
    def test_captured_permission_required_ready_is_verified(self):
        tree, status, action = ready_tree()
        actual_action, actual_status = button.verified_ready(tree)
        self.assertIs(actual_action, action)
        self.assertEqual(actual_status, status.get('text'))

    def test_exact_version_ready_is_verified(self):
        tree, _, action = ready_tree('Version 6.0.203 is ready to install')
        self.assertIs(button.verified_ready(tree)[0], action)

    def test_incomplete_wrong_version_and_error_statuses_are_not_ready(self):
        for message in ('Downloading: 234 / 261 MB', 'Verifying the update…',
                        'Version 6.0.203 is available', 'Version 6.0.75 is ready to install',
                        'The update failed verification. The file will not be installed.',
                        'Allow updates from Mouse in Android settings',
                        'Allow updates from Another app in Android settings, then tap Install.'):
            with self.subTest(message=message), self.assertRaises(ValueError):
                button.verified_ready(ready_tree(message)[0])

    def test_ready_requires_owned_visible_enabled_status_and_install(self):
        for index in (1, 2):
            for key, value in (('package', 'black.mouse.home.debug'), ('package', 'com.other.app'),
                               ('enabled', 'false'), ('bounds', '[42,2500][1038,2600]'),
                               ('resource-id', 'unrelated_control')):
                with self.subTest(index=index, key=key, value=value), self.assertRaises(ValueError):
                    fixture = ready_tree(); fixture[index].set(key, value)
                    button.verified_ready(fixture[0])

    def test_ambiguous_ready_status_is_rejected(self):
        tree, status, _ = ready_tree(); tree.append(copy.deepcopy(status))
        with self.assertRaisesRegex(ValueError, 'Ambiguous'):
            button.verified_ready(tree)

    def test_owned_bare_and_namespaced_tags(self):
        for qualified in (False, True):
            tree, item = app_tree(qualified=qualified)
            self.assertIs(button.app_action(tree, 'update_install'), item)

    def test_foreign_debug_and_disabled_controls_are_not_actions(self):
        for field, value in [('package', 'black.mouse.home.debug'), ('package', 'com.example.web'),
                             ('enabled', 'false'), ('bounds', '[0,0][0,100]')]:
            tree, item = app_tree(); item.set(field, value)
            self.assertIsNone(button.app_action(tree, 'update_install'))

    def test_duplicate_controls_fail(self):
        tree, _ = app_tree(); node(tree, **{'resource-id': 'update_install'})
        with self.assertRaisesRegex(ValueError, 'Ambiguous'):
            button.app_action(tree, 'update_install')

    def test_action_below_scroll_viewport_is_not_tapped(self):
        tree = ET.Element('hierarchy')
        viewport = node(tree, scrollable='true', bounds='[0,0][500,500]')
        node(viewport, **{'resource-id': 'update_install', 'bounds': '[0,600][500,700]'})
        self.assertIsNone(button.app_action(tree, 'update_install'))

    def test_non_scroll_wrapper_does_not_hide_visible_child(self):
        tree = ET.Element('hierarchy')
        wrapper = node(tree, bounds='[0,0][1,1]')
        action = node(wrapper, **{'resource-id': 'update_install', 'bounds': '[0,100][500,200]'})
        self.assertIs(button.app_action(tree, 'update_install'), action)

    def test_ready_install_is_revealed_by_observed_settings_scroll(self):
        tree = ET.Element('hierarchy')
        viewport = node(tree, scrollable='true', bounds='[0,100][500,600]')
        node(viewport, **{'resource-id': 'update_section'})
        node(viewport, text='Version 6.0.203 is ready to install', **{'resource-id': 'update_status'})
        action = node(viewport, **{'resource-id': 'update_install', 'bounds': '[0,700][500,800]'})
        self.assertEqual(button.update_scroll(tree, 'update_install'), (250, 500, 250, 200))
        action.set('bounds', '[0,0][500,80]')
        self.assertEqual(button.update_scroll(tree, 'update_install'), (250, 200, 250, 500))

    def test_busy_updater_and_foreign_pages_are_not_scrolled(self):
        tree = ET.Element('hierarchy')
        viewport = node(tree, scrollable='true', bounds='[0,100][500,600]')
        node(viewport, **{'resource-id': 'update_section'})
        status = node(viewport, text='Downloading: 10 / 270 MB', **{'resource-id': 'update_status'})
        self.assertIsNone(button.update_scroll(tree, 'update_install'))
        self.assertIsNone(button.update_scroll(tree, 'update_download'))
        status.set('text', 'Version 6.0.203 is ready to install')
        for item in tree.iter('node'): item.set('package', 'com.other.app')
        self.assertIsNone(button.update_scroll(tree, 'update_install'))

    def test_actual_settings_switch_is_bound_to_owned_label_and_disclosure(self):
        tree, toggle = settings_tree()
        self.assertIs(button.permission_switch(tree, 'Mouse'), toggle)
        toggle.set('checked', 'true')
        self.assertIs(button.permission_switch(tree, 'Mouse'), toggle)

    def test_wrong_settings_application_fails(self):
        tree, _ = settings_tree('Another browser')
        with self.assertRaisesRegex(ValueError, 'Wrong'):
            button.permission_switch(tree, 'Mouse')

    def test_detached_permission_disclosure_fails(self):
        tree, toggle = settings_tree()
        child = list(toggle)[0]; toggle.remove(child); tree.append(child)
        with self.assertRaisesRegex(ValueError, 'disclosure'):
            button.permission_switch(tree, 'Mouse')

    def test_duplicate_settings_switch_fails(self):
        tree, toggle = settings_tree(); tree.append(copy.deepcopy(toggle))
        with self.assertRaisesRegex(ValueError, 'Ambiguous'):
            button.permission_switch(tree, 'Mouse')

    def test_real_system_update_confirmation(self):
        tree, action = installer_tree()
        self.assertIs(button.installer_confirmation(tree, 'Mouse'), action)

    def test_app_cannot_impersonate_system_confirmation(self):
        tree, action = installer_tree(); action.set('package', button.PACKAGE)
        self.assertIsNone(button.installer_confirmation(tree, 'Mouse'))

    def test_wrong_system_application_fails(self):
        tree, _ = installer_tree(label='Another app')
        with self.assertRaisesRegex(ValueError, 'exact Mouse'):
            button.installer_confirmation(tree, 'Mouse')

    def test_new_install_is_not_update(self):
        tree, action = installer_tree(prompt='Do you want to install this app?'); action.set('text', 'Install')
        with self.assertRaisesRegex(ValueError, 'update'):
            button.installer_confirmation(tree, 'Mouse')


class PublicFeedBinding(unittest.TestCase):
    def test_exact_canonical_signed_test_candidate(self):
        pin, feed, expected = pin_and_feed()
        self.assertEqual(button.candidate_record(pin), expected)
        self.assertEqual(button.validate_feed(feed, pin, expected)['url'], button.APK_URL)

    def test_wrong_authority_or_bytes_fail(self):
        substitutions = {'url': 'http://127.0.0.1/app.apk', 'applicationId': button.PACKAGE + '.debug',
                         'digest': 'sha256:' + 'c' * 64, 'size': 1, 'signerSha256': 'c' * 64,
                         'versionCode': 675, 'version': '6.0.75', 'source': 'c' * 40,
                         'sourceRun': 54321, 'sourceAttempt': 2}
        for key, value in substitutions.items():
            with self.subTest(key=key):
                pin, feed, expected = pin_and_feed(); feed[key] = value
                with self.assertRaises(ValueError):
                    button.validate_feed(feed, pin, expected)

    def test_test_disclosure_and_truthful_scope_are_required(self):
        for key, value in [('notes', 'Ready final release'), ('releaseMode', 'production'),
                           ('productionQualified', True), ('fullAcceptance', True), ('physicalPhoneVerified', True),
                           ('customEngine', False), ('prerelease', False), ('versionCode', True)]:
            with self.subTest(key=key):
                pin, feed, expected = pin_and_feed(); feed[key] = value
                with self.assertRaises(ValueError):
                    button.validate_feed(feed, pin, expected)

    def test_unsupported_android_and_invalid_sealed_record_fail(self):
        pin, feed, expected = pin_and_feed(); feed['minSdk'] = 37
        with self.assertRaises(ValueError): button.validate_feed(feed, pin, expected)
        pin['signedPreflight']['artifact']['files']['release/' + button.APK]['size'] = True
        with self.assertRaises(ValueError): button.candidate_record(pin)


class CandidateInstallGuard(unittest.TestCase):
    baseline = '/owned/upgrade-input/Mouse-Home-6.0.198-Android.apk'

    def test_one_immutable_baseline_install(self):
        guard = button.AdbGuard(self.baseline)
        guard.check(('install', '--no-streaming', self.baseline))
        with self.assertRaisesRegex(ValueError, 'Only one'):
            guard.check(('install', '--no-streaming', self.baseline))

    def test_candidate_cannot_be_declared_baseline(self):
        with self.assertRaisesRegex(ValueError, 'immutable baseline'):
            button.AdbGuard('/owned/release/' + button.APK)

    def test_candidate_silent_installs_and_trust_overrides_are_rejected(self):
        forbidden = [('install', '--no-streaming', '/owned/release/' + button.APK),
                     ('install', '-r', self.baseline), ('install-multiple', '/owned/candidate.apk'),
                     ('shell', 'pm', 'install', '/sdcard/candidate.apk'),
                     ('shell', 'am', 'instrument', '-w', button.PACKAGE + '.test/runner'),
                     ('shell', 'settings', 'put', 'global', 'http_proxy', '127.0.0.1:8000'),
                     ('reverse', 'tcp:8000', 'tcp:8000'), ('shell', 'sh', '-c', 'pm install /sdcard/candidate.apk'),
                     ('shell', 'run-as', button.PACKAGE, 'cat', 'shared_prefs/preferences.xml')]
        for args in forbidden:
            with self.subTest(args=args), self.assertRaises(ValueError):
                button.AdbGuard(self.baseline).check(args)

    def test_only_public_activity_extra_and_readback_are_allowed(self):
        guard = button.AdbGuard(self.baseline)
        launch = ('shell', 'am', 'start', '-W', '-n', button.PACKAGE + '/black.mouse.home.MainActivity')
        guard.check(launch + ('--ez', 'openUpdates', 'true'))
        guard.check(('pull', '/data/app/owned/base.apk', '/owned/readback/base.apk'))
        guard.check(('shell', 'uiautomator', 'dump', '/sdcard/mouse-home60-upgrade-1-1.xml'))
        with self.assertRaises(ValueError):
            guard.check(launch + ('--es', 'updateFeed', 'http://127.0.0.1/fake.json'))


if __name__ == '__main__':
    unittest.main()
