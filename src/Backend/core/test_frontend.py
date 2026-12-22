from html.parser import HTMLParser
from unittest import skipUnless
from urllib.parse import urlsplit

from django.conf import settings
from django.test import SimpleTestCase


class LocalScripts(HTMLParser):
    def __init__(self):
        super().__init__()
        self.paths = []

    def handle_starttag(self, tag, attrs):
        src = dict(attrs).get('src')
        if tag == 'script' and src and not urlsplit(src).netloc:
            self.paths.append(urlsplit(src).path)


@skipUnless((settings.BASE_DIR.parent / 'Frontend').is_dir(), 'Backend-only deployment')
class FrontendAssetsTests(SimpleTestCase):
    def test_splash_uses_the_same_image_as_the_static_site(self):
        self.assertContains(self.client.get('/'), 'src="hospital.jpg"')
        response = self.client.get('/hospital.jpg')
        self.assertEqual(response['Content-Type'], 'image/jpeg')
        self.assertEqual(
            response.content, (settings.BASE_DIR.parent / 'Frontend' / 'hospital.jpg').read_bytes()
        )

    def test_local_page_serves_all_scripts_once_before_boot(self):
        parser = LocalScripts()
        parser.feed(self.client.get('/').content.decode())
        self.assertEqual(parser.paths[-1], 'app.js')
        self.assertEqual(len(parser.paths), len(set(parser.paths)))
        directory = settings.BASE_DIR.parent / 'Frontend' / 'js'
        self.assertSetEqual(
            set(parser.paths),
            {'config.js', 'app.js'} | {f'js/{path.name}' for path in directory.glob('*.js')},
        )
        for path in parser.paths:
            with self.subTest(path=path):
                response = self.client.get('/' + path)
                self.assertEqual(response.status_code, 200)
                self.assertIn('javascript', response['Content-Type'])
                self.assertTrue(response.content)
