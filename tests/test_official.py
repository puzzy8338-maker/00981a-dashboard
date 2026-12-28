import sys, unittest, tempfile, shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from sync_official import announcement_date, verified, archive_export
class OfficialTests(unittest.TestCase):
    def test_date_labels(self):
        self.assertEqual(announcement_date("資料日期:2026/12/28"),"2026-12-28")
        self.assertEqual(announcement_date("資料日期：115/12/28"),"2026-12-28")
        with self.assertRaises(ValueError):announcement_date("2026/12/28")
    def test_actual_official_export(self):
        p=ROOT/'archive/portfolio/ETF_Investment_Portfolio_20261228.xlsx'
        self.assertEqual(verified(p)['date'],"2026-12-28")
        self.assertTrue(verified(p)["date_confirmed"])
        self.assertGreater(len(verified(p)["holdings"]),0)
        with tempfile.TemporaryDirectory() as td:
            d=Path(td); (d/'tmp').mkdir()
            a=d/'tmp'/p.name; b=d/p.name
            shutil.copy2(p,a)
            self.assertEqual(archive_export(a,b),"downloaded")
            shutil.copy2(p,a)
            self.assertEqual(archive_export(a,b),"unchanged")
            self.assertEqual(len(list(d.glob("*.xlsx"))),1)
if __name__=='__main__':unittest.main()
