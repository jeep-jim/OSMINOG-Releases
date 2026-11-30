"""Reject false Port RTC receipts; synthetic mutations are not native proof."""
from pathlib import Path
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]
SETUP = r"""
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const {rtcProof,CHECKS}=require('./tools/mouse647-feature-evidence.cjs');
const sha=raw=>crypto.createHash('sha256').update(raw).digest('hex');
const files=['desktop/port-companion/android/app/src/main/assets/peer.js','desktop/mouse/flash/transfer.js','desktop/mouse/port-data.js'];
const url='stun:127.0.0.1:34781';
function fixture(){
 const peers=[0,1].map(id=>({id,connection:'connected',
  requestedConfig:{iceServers:[],iceTransportPolicy:'all'},
  effectiveConfig:{iceServers:[{urls:[url],username:'',credential:''}],iceTransportPolicy:'all'},
  stats:[
   {id:'pair'+id,type:'candidate-pair',state:'succeeded',nominated:true,localCandidateId:'local'+id,remoteCandidateId:'remote'+id,currentRoundTripTime:.001},
   {id:'local'+id,type:'local-candidate',candidateType:'srflx',protocol:'udp'},
   {id:'remote'+id,type:'remote-candidate',candidateType:'srflx',protocol:'udp'},
   {id:'transport'+id,type:'transport',selectedCandidatePairId:'pair'+id}
  ]}));
 const ledger={events:[{id:0,name:'connectionstatechange',at:1,connection:'connected'},{id:1,name:'connectionstatechange',at:2,connection:'connected'}],pcs:peers};
 return {schema:1,pass:true,chromium:'152.0.7977.130',sandbox:true,loopbackCandidatesEnabledForLocalFixture:true,
  actualRTCPeerConnections:true,ownedInMemoryNativeFixture:true,physicalAndroid:false,androidWebView:false,SAF:false,realOSPermissions:false,
  groups:CHECKS.map(name=>({name,pass:true})),
  source:files.map(file=>({file,sha256:sha(fs.readFileSync(path.join('tools/mouse647-source',file)))})),
  discovery:{implementation:'production bounded STUN Binding, loopback binding for this test',fixtureOnly:true,url,
   stats:{received:2,answered:2,dropped:0,inFlight:0,peers:1,closed:true},closedBeforePayload:true,
   routes:[0,1].map(peer=>({peer,state:'succeeded',nominated:true,local:'srflx',remote:'srflx',protocol:'udp',roundTripTimeSeconds:.001})),
   rtt:{phoneMs:1,macMs:1}},rtc:{connected:structuredClone(ledger),completed:structuredClone(ledger)},
  report:{errors:[],signals:2,events:['rtt','text','file-offer','file-complete'],
   native:['choose-destination','write-block','write-block','complete-file','finish','read-block','source-hash',
    'mac:choose-destination','mac:write-block','mac:write-block','mac:complete-file','mac:finish','mac:read-block','mac:source-hash'],
   payloads:{macToPhone:{bytes:1049353,sha256:'14886280c82cb1c0c7d041d65fa2804396a4b426e7265f50d70e6a67244b4f3c'},
    phoneToMac:{bytes:1048699,sha256:'9a102fe2cd0735a052ec43cf131570a2f34ccf16b48bf49006f7b574e17d5af1'}}}};
}
function rejected(mutations){for(const mutate of mutations){const value=fixture();mutate(value);assert.throws(()=>rtcProof(value));}}
"""


class PortRTC47(unittest.TestCase):
    def check_node(self, code):
        result = subprocess.run(['node', '-'], input=SETUP + '\n' + code, cwd=ROOT,
                                text=True, capture_output=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_raw_direct_routes_payload_receipts_and_owned_scope_pass(self):
        self.check_node(r"""
const value=fixture();assert.equal(rtcProof(value),value);
// Keep the source fixture's actual nominated-pair fallback when the optional
// transport-selected reference is absent. Unselected rows do not define a route.
delete value.rtc.completed.pcs[0].stats[3].selectedCandidatePairId;
value.rtc.completed.pcs[0].stats.push({id:'unused-relay',type:'remote-candidate',candidateType:'relay',protocol:'udp'});
assert.equal(rtcProof(value),value);
for(const type of ['host','prflx']){
 const direct=fixture();
 for(const stage of ['connected','completed'])direct.rtc[stage].pcs[0].stats[1].candidateType=type;
 direct.discovery.routes[0].local=type;
 assert.equal(rtcProof(direct),direct);
}
""")

    def test_claimed_success_cannot_replace_either_raw_peer_ledger(self):
        self.check_node(r"""
rejected([
 v=>delete v.rtc,v=>delete v.rtc.connected,v=>delete v.rtc.completed,
 v=>v.rtc.connected.pcs.pop(),v=>v.rtc.completed.pcs=[],
 v=>v.rtc.connected.pcs[1].id=0,v=>v.rtc.completed.pcs[1].connection='failed',
 v=>v.rtc.connected.pcs[0].stats=[],v=>delete v.rtc.completed.pcs[0].stats,
 v=>v.rtc.connected.pcs[0].stats[0].state='failed',
 v=>v.rtc.completed.pcs[0].stats[0].nominated=false,
 v=>v.rtc.connected.pcs[0].stats[0].localCandidateId='missing',
 v=>v.rtc.completed.pcs[0].stats[2].type='local-candidate',
 v=>v.rtc.connected.pcs[0].stats.push(structuredClone(v.rtc.connected.pcs[0].stats[0]))
]);
""")

    def test_selected_transport_and_normalized_route_must_match_raw_direct_stats(self):
        self.check_node(r"""
rejected([
 v=>v.rtc.connected.pcs[0].stats[1].candidateType='relay',
 v=>v.rtc.completed.pcs[1].stats[2].candidateType='relay',
 v=>v.rtc.completed.pcs[0].stats[1].protocol='tcp',
 v=>v.rtc.connected.pcs[0].stats[3].selectedCandidatePairId='different-pair',
 v=>v.rtc.completed.pcs[1].stats[3].selectedCandidatePairId=null,
 v=>v.discovery.routes[0].remote='host',v=>v.discovery.routes[0].roundTripTimeSeconds=.5,
 v=>v.rtc.connected.pcs[0].stats[0].currentRoundTripTime=-1,
 v=>v.rtc.completed.pcs[1].stats[0].currentRoundTripTime=NaN,
 v=>v.discovery.routes=[]
]);
""")

    def test_only_owned_stun_adapter_and_explicit_nonphysical_limits_are_accepted(self):
        self.check_node(r"""
rejected([
 v=>delete v.discovery,v=>v.discovery.fixtureOnly=false,v=>v.discovery.closedBeforePayload=false,
 v=>v.discovery.url='stun:example.com:3478',v=>v.discovery.url='stun:127.0.0.1:99999',
 v=>v.discovery.stats.closed=false,v=>v.discovery.stats.answered=1,
 v=>v.discovery.stats.received=1,v=>v.discovery.stats.dropped=-1,
 v=>v.discovery.rtt.macMs=NaN,
 v=>v.rtc.connected.pcs[0].requestedConfig.iceServers=[{urls:url}],
 v=>v.rtc.completed.pcs[0].effectiveConfig.iceServers[0].urls=['turn:127.0.0.1:3478'],
 v=>v.rtc.completed.pcs[1].effectiveConfig.iceServers.push({urls:'stun:example.com:3478'}),
 v=>v.rtc.connected.pcs[1].effectiveConfig.iceServers[0].username='external-account',
 ...['physicalAndroid','androidWebView','SAF','realOSPermissions'].map(key=>v=>v[key]=true),
 ...['sandbox','actualRTCPeerConnections','ownedInMemoryNativeFixture','loopbackCandidatesEnabledForLocalFixture'].map(key=>v=>v[key]=false)
]);
""")

    def test_both_exact_multiblock_payload_receipts_are_required(self):
        self.check_node(r"""
rejected([
 v=>delete v.report.payloads,v=>delete v.report.payloads.phoneToMac,
 v=>v.report.payloads.macToPhone.sha256='0'.repeat(64),
 v=>v.report.payloads.phoneToMac.sha256=v.report.payloads.macToPhone.sha256,
 v=>v.report.payloads.macToPhone.bytes--,
 v=>v.report.payloads.phoneToMac.bytes=524288+123,
 v=>v.report.payloads.phoneToMac.sha256=v.report.payloads.phoneToMac.sha256.toUpperCase(),
 v=>v.report.native=v.report.native.filter(name=>name!=='mac:complete-file'),
 v=>v.report.native.splice(v.report.native.indexOf('mac:write-block'),1),
 v=>v.report.errors=['owned receive failed']
]);
""")

    def test_source_digests_and_original_groups_cannot_be_relabelled(self):
        self.check_node(r"""
rejected([
 v=>v.source[0].sha256='a'.repeat(64),v=>v.source[1].file='desktop/unreviewed.js',
 v=>v.source.pop(),v=>v.source.push(structuredClone(v.source[0])),
 v=>v.groups[0].pass=false,v=>v.groups[3].name='unverified-transfer',
 v=>v.groups.pop(),v=>v.pass=false
]);
""")


if __name__ == '__main__':
    unittest.main()
