"""Fail-closed C++ edits. fingerprint(source, rule) is for manual baseline review.

Use a file-scope definition, explicit qualification, signature like int(int) const
(simple named parameters only), function_id='fn_...' or '' for unannotated code.
Set clang_signature to Clang's qualType (e.g. 'int ()') for self-contained,
type-resolved units. Unresolved units use syntax only; never retry failed Clang.

transform/operation: replace_body takes replacement (one UTF-8 compound statement),
requires=['reviewed_body'], postconditions=['body_replaced']. adapt_outer_frame_loop
is an authored fixture protocol only: requires=['outer_running_loop',
'preserve_modal_exit'], postconditions=['frame_yield','preserve_modal_exit'];
actor_calls lists reviewed zero-argument calls allowed between modal and pump.
Optional baseline_revision/input_revision label diagnostic context. Map ranges are
half-open byte offsets. Each transform owns exactly one contiguous edit.
"""
import hashlib
import json
import subprocess

from tree_sitter import Language, Parser
import tree_sitter_cpp

CPP = Language(tree_sitter_cpp.language())
CONTRACTS = {
    'replace_body': (['reviewed_body'], ['body_replaced']),
    'adapt_outer_frame_loop': (['outer_running_loop', 'preserve_modal_exit'],
                               ['frame_yield', 'preserve_modal_exit']),
}


def _walk(root):
    stack = [root]
    while stack:
        node = stack.pop()
        yield node
        stack.extend(reversed(node.children))


def _tokens(node, omit=()):
    return tuple(n.text for n in _walk(node) if not n.child_count and n.type != 'comment'
                 and not any(a.start_byte <= n.start_byte < a.end_byte for a in omit))


def _parse(source):
    root = Parser(CPP).parse(source).root_node
    if root.has_error:
        bad = next(n for n in _walk(root) if n.is_error or n.is_missing)
        raise ValueError(f'C++ parse error at {bad.start_point}: {(bad.parent or bad).text[:100]!r}')
    return root


def _signature(fn, decl):
    params = decl.child_by_field_name('parameters')
    omit = [decl.child_by_field_name('declarator'), fn.child_by_field_name('body')]
    for param in params.named_children:
        if param.type == 'comment':
            continue
        name = param.child_by_field_name('declarator')
        if param.type != 'parameter_declaration' or (name and name.type != 'identifier'):
            raise ValueError('unsupported parameter declarator')
        if name:
            omit.append(name)
    return _tokens(fn, omit)


def _clang(source, fn, signature):
    try:
        result = subprocess.run(['clang++', '-std=c++20', '-x', 'c++', '-fsyntax-only',
                                 '-Xclang', '-ast-dump=json', '-'], input=source, capture_output=True)
    except OSError as exc:
        raise ValueError(f'Clang unavailable: {exc}') from exc
    if result.returncode:
        raise ValueError(f'Clang rejected input: {result.stderr[:500]!r}')
    matches = []
    for item in json.loads(result.stdout)['inner']:
        if item['kind'] not in ('FunctionDecl', 'CXXMethodDecl') or 'includedFrom' in item['loc']:
            continue
        span = item['range']
        if (span['begin'].get('offset') == fn.start_byte and
                span['end'].get('offset') == fn.end_byte - 1):
            matches.append(item['type']['qualType'])
    if matches != [signature]:
        raise ValueError(f'Clang expected {signature}, actual {matches}')


def _resolve(source, rule):
    root = _parse(source)
    symbol = rule['symbol'].encode()
    annotation = rule['function_id'].encode()
    ids, matches, macros = {}, [], []
    for node in _walk(root):
        if node.type.startswith('preproc_'):
            macros.append(node.text)
        if node.type == 'comment' and node.text.startswith(b'// FUNCTION:'):
            key = node.text[12:].strip()
            if key in ids:
                raise ValueError(f'duplicate ID {key!r} at {node.start_point}')
            if not key.startswith(b'fn_') or not key[3:].isdigit():
                raise ValueError(f'invalid recovered ID at {node.start_point}: {key!r}')
            ids[key] = node.next_named_sibling
        if node.type != 'function_definition':
            continue
        decl = node.child_by_field_name('declarator')
        if not decl or decl.type != 'function_declarator':
            continue
        name = decl.child_by_field_name('declarator')
        if name and b''.join(_tokens(name)) == symbol:
            matches.append(node)
    nearby = ids.get(annotation) or (matches[0] if matches else root)
    context = f'{nearby.start_point}: {nearby.text[:140]!r}'
    if len(matches) != 1:
        locations = [str(candidate.start_point) for candidate in matches]
        raise ValueError(f'expected 1 {symbol!r}, actual {len(matches)} at {locations} near {context}')
    fn = matches[0]
    if fn.parent != root or (annotation and ids.get(annotation) != fn) or (not annotation and fn in ids.values()):
        raise ValueError(f'expected 1 file-scope match with ID {annotation!r}, actual 0 near {context}')
    decl = fn.child_by_field_name('declarator')
    body = fn.child_by_field_name('body')
    if not body or body.type != 'compound_statement' or any(n.type.startswith('preproc_') for n in _walk(body)):
        raise ValueError(f'unsupported body near {context}')
    actual = _signature(fn, decl)
    spec = _parse(rule['signature'].replace('(', ' target(', 1).encode() + b' {}')
    if spec.named_child_count != 1 or spec.named_children[0].type != 'function_definition':
        raise ValueError('unsupported signature')
    sample = spec.named_children[0]
    sample_decl = sample.child_by_field_name('declarator')
    if (not sample_decl or sample_decl.type != 'function_declarator' or
            sample_decl.child_by_field_name('declarator').text != b'target' or
            _signature(sample, sample_decl) != actual):
        raise ValueError(f"expected signature {rule['signature']}, actual {actual} near {context}")
    if 'clang_signature' in rule:
        _clang(source, fn, rule['clang_signature'])
    return fn, body, macros


def _frame(body, rule, generated):
    statements = [n for n in body.named_children if n.type != 'comment']
    if ([s.type for s in statements] != ['while_statement', 'return_statement'] or
            _tokens(statements[1]) != (b'return', b'0', b';')):
        raise ValueError('expected one outer loop followed by return 0')
    loop = statements[0]
    block = loop.child_by_field_name('body')
    if (block.type != 'compound_statement' or
            _tokens(loop, [block]) != (b'while', b'(', b'running', b'(', b')', b')')):
        raise ValueError('changed running loop')
    steps = [n for n in block.named_children if n.type != 'comment']
    modal = b'if ( modal ( ) ) { cleanup ( ) ; break ; }'.split()
    if len(steps) < 2 or _tokens(steps[0]) != tuple(modal):
        raise ValueError('changed modal cleanup or exit')
    allowed = rule.get('actor_calls')
    if not isinstance(allowed, list) or not all(isinstance(a, str) and a.isidentifier() for a in allowed):
        raise ValueError('expected reviewed actor_calls')
    if set(allowed).intersection(('pump', 'yieldFrame', 'cleanup', 'running', 'modal')):
        raise ValueError('actor_calls overlaps scheduling')
    for step in steps[1:-1]:
        if not any(_tokens(step) == (a.encode(), b'(', b')', b';') for a in allowed):
            raise ValueError(f'unreviewed frame statement at {step.start_point}: {step.text[:100]!r}')
    call = b'yieldFrame' if generated else b'pump'
    if _tokens(steps[-1]) != (call, b'(', b')', b';'):
        raise ValueError(f'expected final {call!r} call')
    return next(n for n in _walk(steps[-1]) if n.type == 'identifier'), steps[1:-1]


def _inspect(source, rule):
    for field in ('id', 'source', 'profile', 'symbol', 'signature', 'operation'):
        if not isinstance(rule.get(field), str) or not rule[field].strip():
            raise ValueError(f'missing {field}')
    if not isinstance(rule.get('function_id'), str) or rule['profile'] not in ('viewer', 'client'):
        raise ValueError('invalid function_id or profile')
    if type(rule.get('expected_matches')) is not int or rule['expected_matches'] != 1:
        raise ValueError('expected_matches must be 1')
    if not isinstance(rule.get('tests'), list) or not rule['tests'] or not all(
            isinstance(t, str) and t.strip() for t in rule['tests']):
        raise ValueError('missing linked tests')
    operation = rule['operation']
    if operation not in CONTRACTS or (rule.get('requires'), rule.get('postconditions')) != CONTRACTS[operation]:
        raise ValueError('unsupported operation or conditions')
    fn, body, macros = _resolve(source, rule)
    if operation == 'replace_body':
        target, omit = body, []
    else:
        try:
            target, omit = _frame(body, rule, False)
        except ValueError as exc:
            raise ValueError(f'expected 1 safe frame, actual 0 at {body.start_point}: {body.text[:140]!r}: {exc}') from exc
    digest = hashlib.sha256()
    for token in (*macros, *_tokens(fn, omit)):
        digest.update(len(token).to_bytes(8, 'big'))
        digest.update(token)
    return digest.hexdigest(), target


def fingerprint(source, rule):
    return _inspect(source, rule)[0]


def apply(source: bytes, rule: dict) -> tuple[bytes, list[dict]]:
    try:
        digest, target = _inspect(source, rule)
        if rule.get('fingerprint') != digest:
            raise ValueError(f"review fingerprint: expected {rule.get('fingerprint')}, actual {digest} "
                             f'at {target.start_point}: {target.text[:140]!r}')
        frame = rule['operation'] == 'adapt_outer_frame_loop'
        text = 'yieldFrame' if frame else rule.get('replacement')
        if not isinstance(text, str) or not text:
            raise ValueError('missing replacement')
        replacement = text.encode()
        start, end = target.start_byte, target.end_byte
        result = source[:start] + replacement + source[end:]
        _, body, _ = _resolve(result, rule)
        changed = _frame(body, rule, True)[0] if frame else body
        if changed.start_byte != start or changed.text != replacement:
            raise ValueError('replacement escaped its target')
        return result, [dict(original=[start, end], generated=[start, changed.end_byte])]
    except ValueError as exc:
        raise ValueError(f"{rule.get('id')} {rule.get('source')} [{rule.get('baseline_revision', 'baseline')}"
                         f" -> {rule.get('input_revision', 'input')}]: {exc}") from exc
