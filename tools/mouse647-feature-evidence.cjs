'use strict';
// Recompute47 proofs from the reviewed raw bytes. Fixture scope stays explicit.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),crypto=require('node:crypto'),childProcess=require('node:child_process');
const graph=path.join(__dirname,'mouse647-source'),sha=raw=>crypto.createHash('sha256').update(raw).digest('hex');
const files=JSON.parse(fs.readFileSync(path.join(__dirname,'mouse647-source-files.json'),'utf8'));
const passwords=require('./mouse647-source/tools/mouse-647-passwords-acceptance.cjs');
const welcome=require('./mouse647-source/tools/mouse-647-welcome-verify.cjs');
const CHECKS=Object.freeze(['real-direct-RTC-control-and-matched-transport-RTT','clipboard-consent-fence-through-actual-DataChannel',
  'Mac-to-phone-reviewed-Flash-wire-multiple-blocks-SHA-and-receipt','phone-to-Mac-reviewed-Flash-wire-SHA-and-receipt',
  'native-disconnect-closes-real-RTC-and-file-capabilities']);
function sourceBytes(name){assert.ok(Object.hasOwn(files,name),'Unreviewed source '+name);const raw=fs.readFileSync(path.join(graph,name));assert.equal(sha(raw),files[name]);return raw;}
function reader(directory){const root=fs.realpathSync(directory);return name=>{
  assert.ok(typeof name==='string'&&name&&!path.isAbsolute(name)&&!name.includes('\\')&&!name.split('/').includes('..'));
  const file=path.join(root,name),stat=fs.lstatSync(file);assert.ok(stat.isFile()&&!stat.isSymbolicLink()&&stat.size>0&&stat.size<=128*1024**2);
  assert.equal(fs.realpathSync(file),file);return fs.readFileSync(file);
};}
function rtcRoutes(ledger,stunURL){
  assert.ok(ledger&&Array.isArray(ledger.events)&&Array.isArray(ledger.pcs),'Raw Port RTC ledger is missing');
  assert.deepEqual(ledger.pcs.map(pc=>pc.id),[0,1],'Both recorded browser peers are required');
  return ledger.pcs.map(pc=>{
    assert.equal(pc.connection,'connected','Recorded RTC peer is not connected');
    assert.deepEqual(pc.requestedConfig?.iceServers,[],'Shipped Port must not request fixture STUN');
    assert.equal(pc.requestedConfig?.iceTransportPolicy,'all');
    assert.equal(pc.effectiveConfig?.iceTransportPolicy,'all');
    assert.equal(pc.effectiveConfig?.iceServers?.length,1,'Only the owned fixture STUN is permitted');
    const server=pc.effectiveConfig.iceServers[0];
    assert.deepEqual(typeof server.urls==='string'?[server.urls]:server.urls,[stunURL]);
    assert.ok((server.username??'')===''&&(server.credential??'')==='','Fixture STUN must have no credentials');
    assert.ok(Array.isArray(pc.stats)&&pc.stats.length>0,'Raw RTC stats are missing');
    const rows=new Map();
    for(const row of pc.stats){
      assert.ok(row&&typeof row.id==='string'&&row.id&&!rows.has(row.id),'RTC stat identifiers must be unique');
      rows.set(row.id,row);
    }
    // The pinned Port fixture itself requires one succeeded/nominated pair.
    // When Chromium also identifies its selected transport pair, it must agree.
    const candidates=pc.stats.filter(row=>row.type==='candidate-pair'&&row.state==='succeeded'&&row.nominated===true);
    assert.equal(candidates.length,1,'The recorded direct candidate pair did not succeed');
    const pair=candidates[0];
    for(const transport of pc.stats.filter(row=>row.type==='transport')){
      if(transport.selectedCandidatePairId!==undefined&&transport.selectedCandidatePairId!==''){
        assert.equal(transport.selectedCandidatePairId,pair.id,'Selected transport and nominated pair disagree');
      }
    }
    const local=rows.get(pair.localCandidateId),remote=rows.get(pair.remoteCandidateId);
    assert.equal(local?.type,'local-candidate');assert.equal(remote?.type,'remote-candidate');
    for(const candidate of [local,remote]){
      assert.ok(['host','srflx','prflx'].includes(candidate.candidateType),'Relay candidate is not a direct Port route');
      assert.equal(candidate.protocol,'udp','Port fixture route must use UDP');
    }
    assert.ok(Number.isFinite(pair.currentRoundTripTime)&&pair.currentRoundTripTime>=0,'Recorded route RTT is invalid');
    return {peer:pc.id,state:pair.state,nominated:pair.nominated,local:local.candidateType,
      remote:remote.candidateType,protocol:'udp',roundTripTimeSeconds:pair.currentRoundTripTime};
  });
}
function rtcPayload(bytes,multiplier){
  const payload=Buffer.alloc(bytes);
  for(let index=0;index<payload.length;index++)payload[index]=(index*multiplier)%251;
  return {bytes,sha256:sha(payload)};
}
function rtcProof(value){
  assert.equal(value.schema,1);assert.equal(value.pass,true);assert.match(value.chromium,/^\d+\.\d+\.\d+\.\d+$/);
  for(const key of ['actualRTCPeerConnections','sandbox','ownedInMemoryNativeFixture','loopbackCandidatesEnabledForLocalFixture'])assert.equal(value[key],true,key);
  for(const key of ['physicalAndroid','androidWebView','SAF','realOSPermissions'])assert.equal(value[key],false,key);
  assert.deepEqual(value.groups,CHECKS.map(name=>({name,pass:true})));
  const names=['desktop/port-companion/android/app/src/main/assets/peer.js','desktop/mouse/flash/transfer.js','desktop/mouse/port-data.js'];
  assert.deepEqual(value.source,names.map(file=>({file,sha256:sha(sourceBytes(file))})));
  const discovery=value.discovery;
  assert.equal(discovery?.implementation,'production bounded STUN Binding, loopback binding for this test');
  assert.equal(discovery.fixtureOnly,true);assert.equal(discovery.closedBeforePayload,true);
  assert.match(discovery.url,/^stun:127\.0\.0\.1:[1-9][0-9]{0,4}$/);
  assert.ok(Number(discovery.url.split(':').at(-1))<=65535,'Invalid owned STUN port');
  assert.equal(discovery.stats?.closed,true);
  for(const name of ['received','answered','dropped','inFlight','peers']){
    assert.ok(Number.isSafeInteger(discovery.stats[name])&&discovery.stats[name]>=0,'Invalid STUN counter '+name);
  }
  assert.ok(discovery.stats.answered>=2&&discovery.stats.received>=discovery.stats.answered,'Both peers need actual owned STUN replies');
  for(const name of ['phoneMs','macMs'])assert.ok(Number.isFinite(discovery.rtt?.[name])&&discovery.rtt[name]>=0,'Invalid recorded Port RTT');
  assert.deepEqual(discovery.routes,rtcRoutes(value.rtc?.connected,discovery.url),'Route summary differs from raw connected stats');
  rtcRoutes(value.rtc?.completed,discovery.url);
  assert.deepEqual(value.report.errors,[]);assert.ok(Number.isSafeInteger(value.report.signals)&&value.report.signals>0);
  for(const name of ['rtt','text','file-offer','file-complete'])assert.ok(value.report.events.includes(name));
  for(const name of ['choose-destination','write-block','complete-file','finish','read-block','source-hash',
    'mac:choose-destination','mac:write-block','mac:complete-file','mac:finish','mac:read-block','mac:source-hash'])assert.ok(value.report.native.includes(name),name);
  assert.ok(value.report.native.filter(name=>name==='write-block').length>1);
  assert.ok(value.report.native.filter(name=>name==='mac:write-block').length>1);
  // Recompute the two deterministic fixture payloads independently of its pass
  // groups. These receipts concern owned adapters, not a physical phone or SAF.
  assert.deepEqual(value.report.payloads,{macToPhone:rtcPayload(1048576+777,1),
    phoneToMac:rtcPayload(1048576+123,7)},'Port payload byte counts or SHA256 receipts differ');
  return value;
}
function verifyAdb(toolchain,build,pins,installedRoot=null){
  // Source preparation binds the upstream archive and extracted executable.
  // afterPack signs its copied Mach-O; the accepted source manifest separately
  // binds those final packaged bytes, which need not equal the extracted hash.
  assert.equal(toolchain.adb.sourceSHA256,pins.adb.sha256,'ADB upstream archive differs from its reviewed pin');
  assert.match(toolchain.adb.extractedSHA256,/^[a-f0-9]{64}$/);
  assert.deepEqual(toolchain.adb,build.features647?.port?.toolchain?.adb,'ADB extraction receipt differs from the accepted source build');
  const packagedAdbSha256=build.features647?.port?.packagedAdbSha256;
  assert.match(packagedAdbSha256,/^[a-f0-9]{64}$/);
  if(installedRoot!==null){
    const read=reader(installedRoot),adb=path.join(fs.realpathSync(installedRoot),'adb');
    assert.equal(sha(read('adb')),packagedAdbSha256,'Packaged ADB differs from the accepted signed source bytes');
    childProcess.execFileSync('/usr/bin/codesign',['--verify','--strict',adb],
      {encoding:'utf8',stdio:['ignore','pipe','pipe'],timeout:30000,maxBuffer:65536});
    assert.equal(sha(read('adb')),packagedAdbSha256,'Packaged ADB changed during signature verification');
  }
  return packagedAdbSha256;
}
function verify(directory,source,build,{phase='source',installedApp=null}={}){
  assert.match(source,/^[a-f0-9]{40}$/);assert.ok(['source','fresh'].includes(phase));
  assert.equal(build.version,'6.0.47');assert.equal(build.source,source);assert.equal(build.platform,'darwin');assert.equal(build.arch,'arm64');
  const read=reader(directory),record=file=>{const raw=read(file);return{file,bytes:raw.length,sha256:sha(raw)};};
  const sfile='mouse-647-settings-acceptance.json',settings=JSON.parse(read(sfile));
  assert.equal(settings.ok,true);assert.equal(settings.version,'6.0.47');assert.equal(settings.platform,'darwin');assert.equal(settings.arch,'arm64');
  assert.equal(settings.nativeCaptures.length,2);assert.notEqual(settings.writePid,settings.readPid);
  for(const row of settings.artifacts)assert.deepEqual(record(row.file),row);
  const passwordBinding=passwords.bind(directory);
  const welcomePath=path.join(directory,'mouse-647-welcome-evidence'),welcomeFile='mouse-647-welcome-evidence/'+welcome.ACCEPTANCE;
  const actualWelcome=JSON.parse(read(welcomeFile));
  const executableSha256=installedApp?sha(fs.readFileSync(path.join(installedApp,'Contents/MacOS/Mouse Browser'))):build.features647?.welcome?.executableSha256;
  assert.match(executableSha256,/^[a-f0-9]{64}$/);
  assert.deepEqual(actualWelcome,welcome.verify(welcome.filesystemReader(fs.realpathSync(welcomePath)),{source,executableSha256}));
  const rtcFile='mouse-647-port-rtc/summary.json';rtcProof(JSON.parse(read(rtcFile)));
  const companion=JSON.parse(read('port-vendor/runtime/companion-build.json'));
  const toolchain=JSON.parse(read('port-vendor/runtime/build-receipt.json'));
  assert.equal(companion.schema,1);assert.equal(companion.packageName,'black.mouse.port');assert.equal(companion.versionCode,647);assert.equal(companion.versionName,'6.0.47');
  assert.deepEqual(companion.source,{commit:source,workflowRun:Number(build.runId)});
  assert.equal(companion.apk.file,'companion-unsigned.apk');assert.ok(Number.isSafeInteger(companion.apk.bytes)&&companion.apk.bytes>0&&companion.apk.bytes<=64*1024**2);assert.match(companion.apk.sha256,/^[a-f0-9]{64}$/);
  assert.equal(toolchain.schema,1);assert.equal(toolchain.source,source);assert.deepEqual(toolchain.companion,companion);
  const pins=JSON.parse(sourceBytes('desktop/port-vendor/toolchain.json'));
  assert.equal(toolchain.adb.sourceSHA256,pins.adb.sha256);assert.ok(toolchain.adb.architectures.includes('arm64'));
  assert.ok(toolchain.adb.version.includes('Android Debug Bridge version 1.0.41')&&toolchain.adb.version.includes('Version 37.0.1-'));
  assert.deepEqual(toolchain.scrcpy,pins.scrcpy.server);assert.match(toolchain.adb.extractedSHA256,/^[a-f0-9]{64}$/);
  const packagedAdbSha256=verifyAdb(toolchain,build,pins,installedApp?path.join(installedApp,'Contents/Resources/port-tools'):null);
  if(installedApp){
    const root=path.join(installedApp,'Contents/Resources/port-tools');
    assert.deepEqual(JSON.parse(fs.readFileSync(path.join(root,'companion-build.json'),'utf8')),companion);
    assert.deepEqual(JSON.parse(fs.readFileSync(path.join(root,'build-receipt.json'),'utf8')),toolchain);
    for(const[name,size,digest]of [['companion-unsigned.apk',companion.apk.bytes,companion.apk.sha256],['scrcpy-server.jar',pins.scrcpy.server.bytes,pins.scrcpy.server.sha256]]){
      const raw=fs.readFileSync(path.join(root,name));assert.equal(sha(raw),digest);if(size!=null)assert.equal(raw.length,size);
    }
    assert.deepEqual(JSON.parse(fs.readFileSync(path.join(root,'toolchain.json'),'utf8')),pins);
  }
  const bound={source,settings:{...record(sfile),nativeCaptures:settings.nativeCaptures,artifacts:settings.artifacts},passwords:passwordBinding,
    welcome:{...record(welcomeFile),checks:actualWelcome.checks,files:actualWelcome.files,executableSha256},
    port:{rtc:record(rtcFile),checks:[...CHECKS],companion,toolchain,packagedAdbSha256,physicalPhoneVerified:false,androidPermissionsVerified:false,iosCrossAppControl:false},
    systemAuthenticationExercised:false,physicalUserDeviceVerified:false};
  if(phase==='source')assert.deepEqual(build.features647,bound,'Build manifest differs from independently recomputed47 source proof');
  return bound;
}
module.exports={verify,rtcProof,verifyAdb,CHECKS};
if(require.main===module){try{const[directory,source,buildFile,phase,app]=process.argv.slice(2);const result=verify(path.resolve(directory),source,JSON.parse(fs.readFileSync(buildFile,'utf8')),{phase,installedApp:app||null});process.stdout.write(JSON.stringify(result)+'\n');}catch(e){console.error(e.stack||e);process.exitCode=1;}}
