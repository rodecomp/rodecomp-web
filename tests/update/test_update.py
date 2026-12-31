"""Local-only Git histories and fixture versions, never operator release data."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from scripts import update as u


FRAME = b'''// FUNCTION: fn_21322
int CGameMode::Run() {
  while (this->running) {
    pump();
  }
  return 1;
}
'''


def history(repo, entries):
    repo.mkdir(parents=True)
    u.git(repo, 'init', '-q', '-b', 'main')
    data = b''
    for path, content in entries:
        data += b'commit refs/heads/main\ncommitter Fixture <test@invalid> 1700000000 +0000\ndata 4\ntest\n'
        if isinstance(content, bytes):
            data += f'M 100644 inline {path}\ndata {len(content)}\n'.encode() + content + b'\n'
        else:
            data += f'M 160000 {content} {path}\n'.encode()
    subprocess.run(['git','-C',repo,'fast-import','--quiet'], input=data, check=True)
    u.git(repo, 'checkout', '-q', 'main')
    return u.git(repo, 'rev-parse', 'HEAD')


class Local(unittest.TestCase):
    def setUp(self):
        build = u.ROOT/'build'
        build.mkdir(exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=build, prefix='update-test-')
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.store = self.base/'releases'

    def sources(self):
        game = self.base/'game'
        self.new = history(game, [(u.FRAME, FRAME), (u.FRAME, FRAME.replace(b'pump();', b'while (modal()) pump();'))])
        self.old = u.git(game, 'rev-parse','HEAD^')
        plugins = self.base/'plugins'
        history(plugins, [('rodecomp',self.old), ('rodecomp', self.new)])
        self.root = self.base/'port'
        self.lock = dict(schema=1, game=dict(url=str(game), sha=self.old),
                         plugins=dict(url=str(plugins), sha=u.git(plugins,'rev-parse','HEAD^'), game_gitlink=self.old),
                         scenes=dict(sha=u.git(plugins,'rev-parse','HEAD')),
                         reshade=dict(url=str(plugins), sha=u.git(plugins,'rev-parse','HEAD')))
        history(self.root, [('upstream.lock',u.encode(self.lock)), ('.gitignore',b'/build/\n/upstream/\n')])
        self.temp = self.base/'fetch'
        self.temp.mkdir()
        u.checkout(self.root/'upstream/rodecomp', game, self.new)

    def test_isolation_and_ambiguous_revision(self):
        self.sources()
        input_repo = self.root/'upstream/rodecomp'
        u.git(input_repo,'branch','experiment',self.new)
        refs = u.git(input_repo,'show-ref')
        plan = u.resolve(self.root, self.temp, self.lock, 'experiment')
        self.assertEqual(refs, u.git(input_repo,'show-ref'))
        self.assertEqual(plan['pairs']['default']['game']['sha'], self.new)
        self.assertEqual(plan['pairs']['plugin-only']['comparison']['game'], self.old)
        self.assertEqual(plan['pairs']['game-only']['comparison']['game_gitlink'], self.old)
        run = self.root/'build/run'
        report = u.build(self.root, self.temp, run, plan, True)
        failure = report['results']['combined']
        for token in ('game-mode-frame','owner=runtime',self.old,self.new,'expected 1, actual 2',
                      u.FRAME+':3:3',u.FRAME+':4:5'):
            self.assertIn(token, failure['failure'])
        self.assertIn('--frame build/run/default', failure['reproduce'])
        with self.assertRaisesRegex(ValueError,'failed comparison'):
            u.promote(self.root, self.store, run, self.base/'absent')
        self.assertFalse(self.store.exists())
        self.assertEqual(u.clean(input_repo), self.new)

    def test_offline_artifacts_cannot_claim_service_support(self):
        _, payload = self.fixture('offline')
        lock = u.load(payload.parent/'release.lock')
        with self.assertRaisesRegex(ValueError, 'Offline viewer'):
            u.require_client(payload,lock)
        readiness = payload/'client/client-readiness.json'
        wasm = payload/'client/runtime.wasm'
        wasm.write_bytes(b'changed-build')
        report = dict(profile='client',pins=u.pointers(lock),unresolved=['LoginMode.cpp'],
                      link='not attempted',runtime='not attempted',services={})
        readiness.write_bytes(u.encode(report))
        with self.assertRaisesRegex(ValueError,'Incomplete application'):
            u.require_client(payload,lock)
        report.update(unresolved=[],link='passed',runtime='passed')
        readiness.write_bytes(u.encode(report))
        with self.assertRaisesRegex(ValueError,'Untested WASM'):
            u.require_client(payload,lock)
        report['wasm']=u.hash_file(wasm)
        readiness.write_bytes(u.encode(report))
        with self.assertRaisesRegex(ValueError,'Unsupported mandatory service'):
            u.require_client(payload,lock)
    def test_viewer_rejects_mixed_pins(self):
        _, payload = self.fixture('pack')
        root = self.base/'work'
        (root/'build/fixtures').mkdir(parents=True)
        (payload/'assets').rename(root/'build/fixtures/probe-v1')
        (payload/'gateway').rename(root/'gateway')
        (payload/'client').rename(root/'build/viewer')
        lock = u.load(payload.parent/'release.lock')
        (root/'upstream.lock').write_bytes(u.encode(lock))
        manifest = u.load(root/'build/fixtures/probe-v1/manifest.json')
        info = dict(content='pack', digests=manifest['sha256'], pins=dict(game='c'*40,plugins='b'*40),build='fixture')
        version = root/'build/viewer/version.js'
        def write_version():
            version.write_bytes(b'export const {pins} = '+u.encode(info)+b';')
        write_version()
        with self.assertRaisesRegex(ValueError,'Mixed viewer'):
            u.package(root,self.base/'wrong')
        info['pins']['game'] = 'a'*40
        write_version()
        packaged = u.package(root,self.base/'good')
        self.assertEqual(packaged['assets']['sha256'],u.hash_file(root/'build/fixtures/probe-v1/manifest.json'))

    def test_unsigned_review_fails_closed(self):
        history(self.base/'port',[('review/allowed_signers',b'# no release authority\n')])
        staged = self.base/'verify'
        staged.mkdir()
        (staged/'review.json').write_bytes(u.encode(dict(reviewer='untrusted')))
        (staged/'review.json.sig').write_bytes(b'not a signature')
        with self.assertRaises(subprocess.CalledProcessError):
            u.review_gate(self.base/'port',staged,{},None)

    def test_dirty_and_unsafe_input(self):
        self.sources()
        (self.root/'upstream/rodecomp/untracked').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'Dirty'):
            u.resolve(self.root, self.temp, self.lock)
        other = self.base/'other'
        other.mkdir()
        (self.root/'upstream/rodecomp/untracked').unlink()
        with self.assertRaisesRegex(ValueError, 'Unsafe'):
            u.resolve(self.root, other, self.lock, '--upload-pack=bad')

    def fixture(self, label, previous=None):
        path = self.base/label
        payload = path/'payload'
        for part in ('client/app.js','gateway/worker.mjs','assets/data/pack'):
            target = payload/part
            target.parent.mkdir(parents=True)
            target.write_bytes((label+part).encode())
        (payload/'assets/manifest.json').write_bytes(u.encode(dict(id=label, sha256=u.files(payload/'assets/data'))))
        (path/'verification').mkdir()
        (path/'verification/fixture').write_bytes(label.encode())
        lock = dict(game=dict(sha='a'*40),plugins=dict(sha='b'*40,game_gitlink='a'*40),previous=previous,
                    assets=u.assets(payload/'assets'),payload=u.files(payload),verification=u.files(path/'verification'))
        lock['pointers'] = u.pointers(lock)
        data = u.encode(lock)
        (path/'release.lock').write_bytes(data)
        key = u.digest(data)
        destination = self.store/'versions'/key
        destination.parent.mkdir(exist_ok=True,parents=True)
        path.rename(destination)
        return key, destination/'payload'

    def test_atomic_switch_and_rollback(self):
        old, before = self.fixture('old')
        new, after = self.fixture('new',old)
        u.switch(self.store,None,old)
        with (before/'client/app.js').open('rb') as session:
            for reason in ('interrupted deployment','quota exceeded'):
                with patch.object(Path,'replace',side_effect=OSError(reason)), self.assertRaises(OSError):
                    u.switch(self.store,old,new)
                self.assertEqual(u.active(self.store),old)
            u.switch(self.store,old,new)
            with (after/'gateway/worker.mjs').open('rb') as connected:
                u.rollback(self.store,old)
                self.assertEqual(connected.read(), b'newgateway/worker.mjs')
            self.assertEqual(session.read(),b'oldclient/app.js')
        self.assertEqual(u.active(self.store),old)
        self.assertEqual((before/'assets/data/pack').read_bytes(),b'oldassets/data/pack')
        with self.assertRaisesRegex(ValueError,'Stale'):
            u.switch(self.store,new,old)

    def test_corruption_eviction_mixed_cache_and_failed_rollback(self):
        old, before = self.fixture('old')
        new, after = self.fixture('new',old)
        u.switch(self.store,None,old)
        for part in ('client/app.js','gateway/worker.mjs','assets/data/pack'):
            file = after/part
            good = file.read_bytes()
            for wrong in (None,b'bad',(before/part).read_bytes()):
                if wrong is None:
                    file.unlink()
                else:
                    file.write_bytes(wrong)
                with self.assertRaises(ValueError):
                    u.switch(self.store,old,new)
                self.assertEqual(u.active(self.store),old)
            file.write_bytes(good)
        u.switch(self.store,old,new)
        (before/'assets/data/pack').unlink()
        with self.assertRaises(ValueError):
            u.rollback(self.store,old)
        self.assertEqual(u.active(self.store),new)
        pointer = self.store/'current.json'
        altered = u.load(pointer)
        altered['pointers']['game'] = 'c'*40
        pointer.write_bytes(u.encode(altered))
        with self.assertRaisesRegex(ValueError,'pointer mismatch'):
            u.active(self.store)


if __name__ == '__main__':
    unittest.main()
