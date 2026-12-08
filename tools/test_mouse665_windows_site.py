"""Synthetic public-delivery refusal tests; no real download/publication claims."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec=importlib.util.spec_from_file_location('windows65_site_tests',Path(__file__).with_name('mouse665-windows-site.py'))
S=importlib.util.module_from_spec(spec);spec.loader.exec_module(S)
P=S.publisher


def expected():
    records={}
    for kind,version,name in [('macos','6.0.65',P.MAC['package']),('windows','6.0.65',P.KINDS['windows']['package']),
                              ('linux','6.0.42','Mouse-Browser-6.0.42-Linux-x64.AppImage'),('android','6.0.62','Mouse-6.0.62-Android.apk')]:
        records[kind]={'platform':kind,'version':version,'filename':name,'url':'/downloads/'+name,'size':12345,'sha256':'a'*64}
    return records


def catalog():
    rows=expected()
    return {'schema':1,'version':'6.0.65','files':[rows[k] for k in ('macos','windows','linux')],
            'android':rows['android'],'androidTv':copy.deepcopy(P.TV_DOWNLOAD)}


def receipt():
    before={'blobs':{path:hashlib.sha1(path.encode()).hexdigest() for path in P.FEEDS.values()}}
    before['leaves']={path:['100644','blob',sha] for path,sha in before['blobs'].items()}
    after=copy.deepcopy(before);path=P.KINDS['windows']['feed'];after['blobs'][path]='a'*40;after['leaves'][path]=['100644','blob','a'*40]
    return {'schema':1,'version':'6.0.65','scope':'windows','pin':{'scope':'windows'},'pass':True,
            'publisher':'b'*40,'publisherRun':5,'publisherAttempt':1,'channelsActivated':True,'freshPublisherInstallVerified':True,
            'protectedFeedsAndPredecessorsPreserved':True,'actual56UpgradeVerified':True,'actualSignedIn56UpgradeVerified':True,'windowsOnlyPublication':True,
            'macos65PublicationVerified':True,'ownerContinuityVerified':True,'mouseTvPreserved':True,'physicalPhoneVerified':False,'physicalUserDeviceVerified':False,'fullAcceptance':False,
            'releases':{'windows':{}},'feedIntent':{'blobs':{path:'a'*40},'feeds':{'windows':{}}},
            'registryBefore':before,'registryAfter':after}


class WindowsSiteRefusals(unittest.TestCase):
    def test_catalog_requires_exact_windows_and_preserves_mac_android_linux(self):
        value=catalog();S.validate_catalog(value,expected())
        for kind,field,bad in [('windows','filename','different.exe'),('macos','sha256','b'*64),('linux','version','6.0.41'),('android','size',12346)]:
            wrong=copy.deepcopy(value);rows=wrong['files']+[wrong['android']]
            next(row for row in rows if row['platform']==kind)[field]=bad
            with self.assertRaises(ValueError):S.validate_catalog(wrong,expected())
        wrong=copy.deepcopy(value);wrong['files'].append(copy.deepcopy(wrong['files'][1]))
        with self.assertRaises(ValueError):S.validate_catalog(wrong,expected())

    def test_website_cannot_accept_missing_mac_completion_or_upgrade(self):
        value=receipt();S.validate_receipt(value,'b'*40,5,1)
        for key in ('macos65PublicationVerified','actual56UpgradeVerified','actualSignedIn56UpgradeVerified','ownerContinuityVerified','freshPublisherInstallVerified','protectedFeedsAndPredecessorsPreserved'):
            wrong=copy.deepcopy(value);wrong[key]=False
            with self.assertRaises(ValueError):S.validate_receipt(wrong,'b'*40,5,1)
        with self.assertRaises(ValueError):S.validate_receipt(value,'c'*40,5,1)
        with self.assertRaises(ValueError):S.validate_receipt(value,'b'*40,5,2)

    def test_tv_cannot_disappear_or_change_beneath_windows_publication(self):
        value=catalog();feed={'version':P.TV_DOWNLOAD['version'],'url':'https://mouse.black'+P.TV_DOWNLOAD['url'],
                              'size':P.TV_DOWNLOAD['size'],'digest':'sha256:'+P.TV_DOWNLOAD['sha256']}
        S.validate_television_catalog(value,feed)
        for change in [lambda v:v.pop('androidTv'),lambda v:v['androidTv'].update(sha256='b'*64),lambda v:v['androidTv'].update(url='https://external.invalid/installer.apk')]:
            wrong=copy.deepcopy(value);change(wrong)
            with self.assertRaises(ValueError):S.validate_television_catalog(wrong,feed)

    def test_visible_windows_card_and_version_must_match_exact_same_origin_package(self):
        rows=expected()
        def html(items):
            return ('<html lang="ru">'+''.join('<a class="download" data-platform="'+kind+'" href="'+row['url']+'" download="'+row['filename']+'"></a><span data-download-version="'+kind+'">v'+row['version']+'</span>' for kind,row in items.items() if kind!='android')+'</html>').encode()
        S.validate_page(html(rows),rows,'/ru/')
        wrong=copy.deepcopy(rows);wrong['windows']['url']='/downloads/old.exe'
        with self.assertRaises(ValueError):S.validate_page(html(wrong),rows,'/ru/')
        wrong=copy.deepcopy(rows);wrong['windows']['version']='6.0.56'
        with self.assertRaises(ValueError):S.validate_page(html(wrong),rows,'/ru/')
        with self.assertRaises(ValueError):S.validate_page(html(rows)+b'https://github.com/owner/releases',rows,'/ru/')

    def test_public_feed_recheck_includes_the_preserved_mac_and_selected_windows(self):
        value=receipt();raws={}
        for kind,path in P.FEEDS.items():
            data={'fixture':kind};raw=json.dumps(data).encode();raws[path]=raw
            blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
            value['registryAfter']['blobs'][path]=blob
            if kind!='windows':value['registryBefore']['blobs'][path]=blob
            else:value['feedIntent']['feeds'][kind]=data
        def get(url):return raws[url.removeprefix(S.RAW).split('?')[0]]
        with tempfile.TemporaryDirectory() as temp,patch.object(S,'get_small',side_effect=get):
            observed=S.verify_feeds(value,'b'*40,Path(temp),'before')
            self.assertEqual(set(observed),set(P.FEEDS))
            raws[P.MAC['feed']]=b'{"fixture":"changed"}'
            with self.assertRaisesRegex(ValueError,'Current public feed'):S.verify_feeds(value,'b'*40,Path(temp),'after')

    def test_download_script_cannot_change_mandatory_records_or_redirect(self):
        value=catalog();raw=('window.MOUSE_DOWNLOADS_CURRENT = '+json.dumps(value)+';').encode()
        self.assertEqual(S.validate_script(raw,value),value)
        wrong=copy.deepcopy(value);wrong['files'][1]['size']+=1
        with self.assertRaises(ValueError):S.validate_script(('window.MOUSE_DOWNLOADS_CURRENT = '+json.dumps(wrong)+';').encode(),value)
        with self.assertRaisesRegex(ValueError,'must not redirect'):S.NoRedirect().redirect_request(None,None,None,None,None,None)


if __name__=='__main__':unittest.main()
