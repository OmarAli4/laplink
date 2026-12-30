"""Every text marked for translation needs an Arabic version."""
import ast
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase
from django.utils.translation import override
from django.utils.translation.trans_real import translation

APPS = ('shop', 'cart', 'orders', 'coupons', 'emails')
TRANS = re.compile(r"""{%\s*(?:trans|translate)\s+(?:"([^"]+)"|'([^']+)')""")
BLOCK = re.compile(r'{%\s*blocktrans(?:late)?\b.*?%}(.*?){%\s*endblocktrans', re.S)
ARABIC = re.compile('[\u0600-\u06ff]')


def marked_texts():
    for app in APPS:
        for path in (Path(settings.BASE_DIR) / app).rglob('*'):
            if path.suffix in ('.html', '.txt') and 'admin' not in path.parts:
                source = path.read_text(encoding='utf-8')
                for double, single in TRANS.findall(source):
                    yield double or single, path
                for text in BLOCK.findall(source):
                    yield re.sub(r'{{\s*(\w+)\s*}}', r'%(\1)s', text), path
            elif path.suffix == '.py' and not {'tests', 'migrations', 'management'} & set(path.parts):
                for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
                    if (isinstance(node, ast.Call) and getattr(node.func, 'id', '') in ('_', 'gettext')
                            and node.args and isinstance(node.args[0], ast.Constant)):
                        yield node.args[0].value, path


class TranslationTests(SimpleTestCase):
    def test_every_marked_text_has_arabic(self):
        with override('ar'):
            catalog = translation('ar')
            missing = {f'{path.name}: {text}' for text, path in marked_texts()
                       if not ARABIC.search(text) and catalog.gettext(text) == text and re.search('[A-Za-z]{2}', text)}
        self.assertFalse(missing, "\n".join(sorted(missing)))
