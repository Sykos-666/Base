"""redact.py -- rimuove identificativi cloud e path utente dai dati di consegna.

Sostituisce, in tutti i file indicati:
    urn:adsk...                      -> urn:adsk.<redacted>
    vf.<token>>=6 caratteri          -> vf.<redacted>
    C:\\Users\\<nome>\\...            -> C:\\Users\\<user>\\...
    /Users/<nome>/...                -> /Users/<user>/...

Uso:
    python redact.py <cartella>
"""
import os
import re
import sys

RULES = [
    (re.compile(r'urn:adsk[^"\'\\\s,;)}\]]*'), 'urn:adsk.<redacted>'),
    (re.compile(r'vf\.[A-Za-z0-9_\-]{6,}'), 'vf.<redacted>'),
    (re.compile(r'([A-Za-z]:\\\\?Users\\\\?)[^\\\\/"\']+'), r'\1<user>'),
    (re.compile(r'(/Users/)[^"\'\s\)\}\]]+'), r'\1<user>'),
]

TEXT_EXT = {'.json', '.jsonl', '.csv', '.txt', '.md'}


def redact_file(path):
    with open(path, 'r', encoding='utf-8', errors='replace') as f:
        txt = f.read()
    orig = txt
    for rx, repl in RULES:
        txt = rx.sub(repl, txt)
    if txt != orig:
        with open(path, 'w', encoding='utf-8', newline='') as f:
            f.write(txt)
        return True
    return False


def main(root):
    changed = []
    for dp, dn, fn in os.walk(root):
        for f in fn:
            if os.path.splitext(f)[1].lower() in TEXT_EXT:
                p = os.path.join(dp, f)
                if redact_file(p):
                    changed.append(os.path.relpath(p, root))
    print(f"file modificati: {len(changed)}")
    for c in changed:
        print("  ", c)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '.')
