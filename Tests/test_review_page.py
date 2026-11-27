"""Review page builder and edge metrics of the reference-to-sprite toolkit."""
import importlib.util
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
REVIEW = ROOT/'Pipelines/UnityUIAssets/review'
sys.path.insert(0, str(REVIEW))
HAS_IMAGE_LIBS = all(importlib.util.find_spec(name) for name in ['numpy', 'PIL', 'scipy'])


@unittest.skipUnless(HAS_IMAGE_LIBS, 'numpy, Pillow and scipy are installed in the application environment')
class ReviewPageTests(unittest.TestCase):
    def spec(self, folder):
        import numpy as np
        from PIL import Image
        ref = np.full((200, 300, 3), (90, 160, 220), np.uint8)
        Image.fromarray(ref).save(folder/'screen.png')
        sprite = np.zeros((40, 40, 4), np.uint8)
        sprite[8:32, 8:32] = (200, 60, 40, 255)
        Image.fromarray(sprite).save(folder/'cur.png')
        Image.fromarray(sprite).save(folder/'new.png')
        choices = [{'id': 'replace', 'label': 'Заменить', 'tone': 'ok', 'needs_candidate': True, 'help': 'взять новую'},
                   {'id': 'keep', 'label': 'Оставить', 'tone': 'neutral', 'help': 'как есть'}]
        records = [{'key': '1', 'id': 'a</script>', 'sec': 'Home', 'ver': 'V6', 'path': 'Home/a.png', 'current': str(folder/'cur.png'),
                    'ref': {'image': str(folder/'screen.png'), 'box': [20, 20, 80, 70]}, 'candidates': [{'label': 'new', 'path': str(folder/'new.png')}],
                    'meta': ['m'], 'advice': 'why', 'recommend': 'replace', 'badges': []},
                   {'key': '2', 'id': 'b', 'sec': 'Home', 'ver': 'V5', 'path': 'Home/b.png', 'current': str(folder/'cur.png'),
                    'ref': None, 'candidates': [], 'meta': [], 'advice': '', 'recommend': 'keep', 'badges': []}]
        return {'title': 'Test Review', 'lead': 'x', 'collection': 'c1', 'storage_key': 'k1', 'sections': {'Home': 'Главный'},
                'choices': choices, 'records': records}

    def test_page_embeds_images_and_data_safely(self):
        import build_review_page
        with tempfile.TemporaryDirectory() as d:
            page = build_review_page.build(self.spec(Path(d)))
        self.assertTrue(page.startswith('<title>Test Review</title>'))
        self.assertEqual(page.count('</script>'), 1, 'data must not close the script tag')
        data = re.search(r'const RECORDS = (\[.*?\]);\nconst IMG', page, re.S).group(1)
        recs = json.loads(data.replace('\\u003c', '<'))
        self.assertEqual([r['id'] for r in recs], ['a</script>', 'b'])
        self.assertEqual(recs[0]['cands'], [{'label': 'new', 'note': ''}])
        self.assertTrue(recs[0]['hasRef'])
        self.assertFalse(recs[1]['hasRef'])
        for key in ('1_r', '1_s', '1_c0', '2_s'):
            self.assertIn('"' + key + '": "data:image/jpeg;base64,', page)
        self.assertNotIn('"2_r"', page)
        self.assertIn("claude?.use?.('db')", page)

    def test_edge_metrics_find_light_spill_only(self):
        import numpy as np
        from PIL import Image
        import edge_metrics
        a = np.zeros((40, 40, 4), np.uint8)
        a[10:30, 10:30] = (60, 40, 30, 255)
        a[9, 10:30] = (220, 220, 220, 128)          # light spill on the soft edge
        a[30, 10:30] = (60, 40, 30, 128)            # clean soft edge
        halo, fringe = edge_metrics.edges(Image.fromarray(a))
        self.assertAlmostEqual(halo, 0.5)
        self.assertEqual(fringe, 0.0)
        self.assertEqual(edge_metrics.body_diff(Image.fromarray(a), Image.fromarray(a)), 0.0)


if __name__ == '__main__':
    unittest.main()
