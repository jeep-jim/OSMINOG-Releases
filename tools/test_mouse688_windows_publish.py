"""Offline controls for the Mac-preserving Windows 6.0.88 publication."""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile


def load(name):
    path = Path(__file__).with_name('mouse688-windows-' + name + '.py')
    spec = importlib.util.spec_from_file_location('windows88_' + name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pub, site = load('publish'), load('site')
pin = pub.read(Path(__file__).with_name('mouse688-windows-pin.json'))


class Windows88(unittest.TestCase):
    def test_publication_contract(self):
        pub.verify_pin(pin)
        self.assertEqual(pub.VERSION, '6.0.88')
        self.assertEqual(pub.VERSION, site.WINDOWS_VERSION)
        self.assertEqual(pub.FEED, site.WINDOWS_FEED)
        self.assertTrue(pub.exact_sha(site.PRESERVED['macos'][1]))
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['mouse-windows-v6.0.87-x64'],
                         '8425739940bf158715a8a1ee2aae586545ccbe22')
        self.assertEqual(pub.PREDECESSOR_TAG_COMMITS['quadro-macos-v6.0.88-arm64'], pub.MAC_PUBLISHER)
        text = (Path(__file__).resolve().parents[1] / pub.WORKFLOW).read_text(encoding='utf-8')
        self.assertEqual(text.count('contents: write'), 1)
        for item in [pub.BRANCH, pub.PACKAGE, pin['source'], pin['package']['sha256'],
                     '--size ' + str(pin['package']['size']), 'mouse688-voice-check.cjs',
                     'mouse688-windows-parity.py', 'npm ci --ignore-scripts', 'Get-AuthenticodeSignature']:
            self.assertIn(item, text)
        self.assertNotIn('electron-builder', text)

    def test_pin_tampering(self):
        for keys in [('source',), ('run',), ('attempt',), ('branch',), ('workflowSha256',), ('readiness',),
                     ('jobs','native','id'), ('jobs','ui','name'), ('package','sha256'), ('package','size'),
                     ('artifacts','proof','sha256'), ('artifacts','installer','id')]:
            changed = deepcopy(pin)
            target = changed
            for key in keys[:-1]:
                target = target[key]
            target[keys[-1]] = None
            with self.subTest(keys=keys), self.assertRaises(ValueError):
                pub.verify_pin(changed)

    def test_published_mac_asset(self):
        tag = 'quadro-macos-v6.0.88-arm64'
        name = 'Mouse-Browser-6.0.88-mac-arm64.dmg'
        item = dict(name=name, state='uploaded', size=pub.MAC_PACKAGE['size'],
                    digest='sha256:' + pub.MAC_PACKAGE['sha256'],
                    browser_download_url=f'https://github.com/{pub.RELEASE_REPO}/releases/download/{tag}/{name}')
        release = dict(tag_name=tag, draft=False, assets=[item])
        pub.verify_protected_macos(release)
        for key in item:
            with self.subTest(key=key), self.assertRaises(ValueError):
                pub.verify_protected_macos({**release, 'assets': [{**item, key: None}]})
        with self.assertRaises(ValueError):
            pub.verify_protected_macos({**release, 'draft': True})

    def test_real_settings_summary(self):
        proof = dict(schema=1, version=pub.VERSION, platform='win32', arch='x64',
                     ok=True, actual87UpgradeVerified=True, fixtureTransportOnly=True,
                     physicalUserDeviceVerified=False, publicChannelDownloadVerified=False,
                     automaticRelaunch=True, profileReadBack=True, updateButtonVerified=True, phase='complete',
                     predecessorSource='8fa8108524c68016c157a817c0c71409debeb40c',
                     predecessorSHA256='476a6892acb16be43d655854cf824126f196ce8b21ca2654180578a6b4003b1b',
                     fromVersion='6.0.87', toVersion=pub.VERSION, source=pin['source'],
                     runId=str(pin['run']), attempt=str(pin['attempt']), package=dict(name=pub.PACKAGE, **pin['package']),
                     nativeInputs=['#settings-button','#settings-sidebar-update','#update-download','#update-install'],
                     preserved=dict(cookiePreserved=True,localStoragePreserved=True,bookmarkPreserved=True,
                                    tabPreserved=True,preferencesPreserved=True))

        def verify(data):
            def supply(repo, item, path):
                if item == pin['artifacts']['proof']:
                    with zipfile.ZipFile(path, 'w') as z:
                        z.writestr('win88-upgrade/summary.json',json.dumps(data))

            with tempfile.TemporaryDirectory() as tmp, patch.object(pub, 'extract'), \
                    patch.object(pub, 'source_provenance', return_value={'jobs':{'native':{'conclusion':'success'}}}), \
                    patch.object(pub, 'download_artifact', side_effect=supply), patch('builtins.print'):
                self.assertEqual(pub.checked_package(pin, Path(tmp)), Path(tmp)/'release'/pub.PACKAGE)

        verify(proof)
        for key, value in [('actual87UpgradeVerified', False), ('fromVersion', '6.0.86'), ('automaticRelaunch', False),
                           ('nativeInputs', []), ('package', {}), ('preserved', {}), ('predecessorSHA256', '0' * 64),
                           ('publicChannelDownloadVerified', True), ('physicalUserDeviceVerified', True)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify({**proof,key:value})

    def test_only_windows_feed_may_change(self):
        leaves = {path:['100644','blob','a'*40] for path in (*pub.PROTECTED_FEEDS, 'registry.json')}
        before = dict(commit=pub.REGISTRY,tree='1'*40,leaves=leaves)
        commit = '2'*40
        changed = {}

        def serve(path, method='GET', data=None):
            if path.endswith('/git/trees'):
                self.assertEqual(method,'POST')
                self.assertEqual(len(data['tree']),1)
                entry = data['tree'][0]
                self.assertEqual(entry['path'],pub.FEED)
                raw = entry['content'].encode()
                self.assertEqual(json.loads(raw)['digest'],'sha256:'+pin['package']['sha256'])
                blob = hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
                changed.update({**leaves,pub.FEED:['100644','blob',blob]})
                return {'sha':'3'*40}
            if path.endswith('/git/commits'):
                self.assertEqual(data['parents'],[pub.REGISTRY])
                return {'sha':commit}
            if path.endswith('/git/ref/heads/main'):
                return {'object':{'sha':pub.REGISTRY}}
            self.assertEqual((path,method,data),(pub.BASE+'/git/refs/heads/main','PATCH',{'sha':commit,'force':False}))

        for other in [None,'channels/mouse/macos-arm64.json','registry.json']:
            def state():
                result = deepcopy(changed)
                if other:
                    result[other][2] = 'b'*40
                return dict(commit=commit,leaves=result)

            with patch.object(pub,'snapshot',return_value=before), patch.object(pub,'api',side_effect=serve), \
                    patch.object(pub,'registry_state',side_effect=state), patch('builtins.print'):
                args = (before,pin,{'published_at':'2026-12-13T00:00:00Z'},'4'*40)
                if other:
                    with self.assertRaises(ValueError):
                        pub.activate(*args)
                else:
                    pub.activate(*args)

    def test_visible_buttons_on_three_localized_routes(self):
        expected = {}
        for kind, version, suffix in [('windows',pub.VERSION,'Windows-x64.exe'),
                                      ('macos','6.0.88','mac-arm64.dmg'), ('linux','6.0.42','Linux-x64.AppImage')]:
            name = f'Mouse-Browser-{version}-{suffix}'
            expected[kind] = dict(version=version,filename=name,url='/downloads/'+name)
        links=''.join(f'<a class="download" data-platform="{k}" href="{v["url"]}" download="{v["filename"]}" '
                      f'aria-label="v{v["version"]}"></a><span data-download-version="{k}">v{v["version"]}</span>'
                      for k,v in expected.items())
        for path in site.PAGES:
            lang = 'en' if path=='/en/' else 'ru'
            raw = f'<html lang="{lang}"><script src="/downloads-current.js"></script>{links}</html>'.encode()
            site.check_page(path,raw,expected)
            for bad in [raw.replace(b'6.0.88-Windows',b'6.0.87-Windows'), raw.replace(b'6.0.88-mac',b'6.0.87-mac'),
                        raw.replace(b'/downloads/',b'https://github.com/'), raw.replace(b'<a ',b'<a hidden ')]:
                with self.assertRaises(ValueError):
                    site.check_page(path,bad,expected)


if __name__=='__main__':
    unittest.main()
