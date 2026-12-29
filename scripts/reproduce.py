"""Repeat the syntax audit in a fresh output directory and compare to the baseline."""
import hashlib
from pathlib import Path
import tempfile

import audit
from sandbox import BUILD, snapshot


def main():
    baseline = audit.OUT
    before = snapshot()
    if before != audit.load(BUILD / 'inputs.json'):
        raise RuntimeError('Baseline source mismatch')
    repeat = Path(tempfile.mkdtemp(dir=BUILD, prefix='audit-'))
    print(repeat, flush=True)
    audit.execute(repeat)
    if before != snapshot():
        raise RuntimeError('Source mismatch after second sweep')
    hashes = {}
    for name in ['compile_commands.json', 'reports/inventory.json', 'reports/diagnostics.json',
                 'reports/adaptations.json', 'reports/codes.json', 'reports/summary.txt']:
        def digest(path):
            return hashlib.sha256(path.read_bytes().replace(b'\r\n', b'\n')).hexdigest()
        hashes[name] = digest(repeat / name)
        if hashes[name] != digest(baseline.parent / name):
            raise RuntimeError(f'Audit mismatch: {name}')
    audit.save(repeat / 'verified.json', dict(inputs=before, hashes=hashes))
    print('Matched all six audit outputs')


if __name__ == '__main__':
    main()
