"""Synthetic ADB provenance mutations; these are not native codesign proof."""
from pathlib import Path
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]
SETUP = r"""
const assert=require('node:assert/strict'),fs=require('node:fs'),os=require('node:os'),path=require('node:path'),crypto=require('node:crypto');
const childProcess=require('node:child_process');
const {verifyAdb}=require('./tools/mouse647-feature-evidence.cjs');
const sha=value=>crypto.createHash('sha256').update(value).digest('hex');
const extracted=Buffer.from('synthetic upstream ADB bytes, not a Mach-O');
const signed=Buffer.from('synthetic signed ADB bytes, not native acceptance');
const pins={adb:{sha256:sha('synthetic pinned upstream archive')}};
const toolchain={adb:{sourceSHA256:pins.adb.sha256,extractedSHA256:sha(extracted),architectures:['arm64'],version:'synthetic'}};
const build={features647:{port:{toolchain:structuredClone(toolchain),packagedAdbSha256:sha(signed)}}};
function withDirectory(fn){const root=fs.mkdtempSync(path.join(os.tmpdir(),'mouse647-adb-test-'));try{fn(root);}finally{fs.rmSync(root,{recursive:true,force:true});}}
function withCodesign(fn,body){const original=childProcess.execFileSync;childProcess.execFileSync=fn;try{body();}finally{childProcess.execFileSync=original;}}
"""


class AdbProvenance47(unittest.TestCase):
    def check_node(self, code):
        result = subprocess.run(['node', '-'], input=SETUP + '\n' + code, cwd=ROOT,
                                text=True, capture_output=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_raw_and_signed_hashes_remain_separate_bindings(self):
        self.check_node(r"""
assert.notEqual(sha(extracted),sha(signed));
assert.equal(verifyAdb(toolchain,build,pins),sha(signed));
assert.equal(toolchain.adb.extractedSHA256,sha(extracted));
assert.equal(toolchain.adb.sourceSHA256,pins.adb.sha256);
""")

    def test_signed_bytes_require_the_accepted_hash_and_strict_native_verifier(self):
        self.check_node(r"""
withDirectory(root=>{
 fs.writeFileSync(path.join(root,'adb'),signed);let called=0;
 withCodesign((command,args)=>{
  called++;assert.equal(command,'/usr/bin/codesign');
  assert.deepEqual(args,['--verify','--strict',path.join(fs.realpathSync(root),'adb')]);
  return '';
 },()=>assert.equal(verifyAdb(toolchain,build,pins,root),sha(signed)));
 assert.equal(called,1);
});
""")

    def test_missing_malformed_and_substituted_provenance_is_rejected(self):
        self.check_node(r"""
for(const value of [undefined,null,'',42,'g'.repeat(64),'A'.repeat(64),'a'.repeat(63)]){
 const bad=structuredClone(build);bad.features647.port.packagedAdbSha256=value;
 assert.throws(()=>verifyAdb(toolchain,bad,pins));
}
for(const key of ['sourceSHA256','extractedSHA256']){
 const bad=structuredClone(toolchain);bad.adb[key]='b'.repeat(64);
 assert.throws(()=>verifyAdb(bad,build,pins));
}
const missing=structuredClone(build);delete missing.features647.port.toolchain;
assert.throws(()=>verifyAdb(toolchain,missing,pins));
const raw=structuredClone(toolchain),accepted=structuredClone(build);raw.adb.extractedSHA256='invalid';accepted.features647.port.toolchain=raw;
assert.throws(()=>verifyAdb(raw,accepted,pins));
""")

    def test_raw_or_corrupt_bytes_cannot_replace_the_signed_package(self):
        self.check_node(r"""
withDirectory(root=>{
 for(const bytes of [extracted,Buffer.concat([signed,Buffer.from('changed')])]){
  fs.writeFileSync(path.join(root,'adb'),bytes);
  withCodesign(()=>assert.fail('Hash mismatch must fail before codesign'),
   ()=>assert.throws(()=>verifyAdb(toolchain,build,pins,root),/Packaged ADB differs/));
 }
});
""")

    def test_linked_adb_cannot_enter_signature_verification(self):
        self.check_node(r"""
withDirectory(root=>{
 fs.writeFileSync(path.join(root,'other'),signed);fs.symlinkSync('other',path.join(root,'adb'));
 let called=false;
 withCodesign(()=>{called=true;},()=>assert.throws(()=>verifyAdb(toolchain,build,pins,root)));
 assert.equal(called,false);
});
""")

    def test_codesign_failure_or_concurrent_byte_change_cannot_pass(self):
        self.check_node(r"""
withDirectory(root=>{
 fs.writeFileSync(path.join(root,'adb'),signed);
 withCodesign(()=>{throw Error('synthetic codesign rejection');},
  ()=>assert.throws(()=>verifyAdb(toolchain,build,pins,root),/codesign rejection/));
 withCodesign(()=>{fs.appendFileSync(path.join(root,'adb'),'changed');return '';},
  ()=>assert.throws(()=>verifyAdb(toolchain,build,pins,root),/changed during signature verification/));
});
""")


if __name__ == '__main__':
    unittest.main()
