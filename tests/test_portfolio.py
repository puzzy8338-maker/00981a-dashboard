import sys, unittest, tempfile, json
from pathlib import Path
from openpyxl import Workbook
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from portfolio import parse,file_date,number
from prices import iso,required_pairs,missing,market_rows
class PortfolioTests(unittest.TestCase):
    def test_real_latest_and_old(self):
        latest=parse(ROOT/'archive/portfolio/ETF_Investment_Portfolio_20261224.xlsx')
        first=parse(ROOT/'archive/portfolio/ETF_Investment_Portfolio_20251017.xlsx')
        self.assertEqual(latest['summary']['nav'],19.49)
        self.assertEqual(latest['summary']['tx_lots'],1533)
        self.assertAlmostEqual(latest['summary']['cash_weight'],(7437270690-11738794200)/235527422360*100)
        self.assertEqual(first['summary']['tx_lots'],0)
        self.assertEqual(first['summary']['reported_cash_weight'],1.88)
        self.assertTrue(first['date_confirmed'])
    def test_rollover_and_numeric_percent(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'ETF_Investment_Portfolio_20261218.xlsx'
            w=Workbook();s=w.active
            for r in [
                ['資料日期：115/12/18'],['淨資產','NTD 100,000,000'],['流通在外單位數',5000000],
                ['每單位淨值',20],['項目','金額','權重'],['現金',20000000,'20%'],
                ['期貨(名目本金)',10000000,'10%'],
                ['期貨代號','期貨名稱','持股權重','口數','契約年月'],
                ['TX','台指期貨','5%',100,'2026/12'],['TX','台指期貨','5%',150,'2027/01'],
                [],['股票代號','股票名稱','股數','持股權重'],[50,'元大台灣50',30000,.05],[2330,'台積電',10000,'1.2%']]:s.append(r)
            s.cell(13,4).number_format='0.00%';w.save(path)
            p=parse(path)
            self.assertEqual(p['summary']['tx_lots'],250)
            self.assertEqual(p['summary']['cash_weight'],10)
            self.assertEqual(p['holdings'][0]['code'],'0050')
            self.assertEqual(p['holdings'][0]['weight'],5)
            self.assertEqual(len(p['futures']),2)
    def test_date_validation(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'ETF_Investment_Portfolio_20261218.xlsx'
            w=Workbook();w.active.append(['資料日期：115/12/17']);w.save(path)
            with self.assertRaises(ValueError):parse(path)
    def test_missing_prices_and_exchange_dates(self):
        self.assertEqual(iso('115/12/24'),'2026-12-24')
        self.assertEqual(file_date('ETF_Investment_Portfolio_20261001 (1).xlsx'),'2026-10-01')
        p={'2330':{'2026-12-24':[1000,'TEST']}}
        ds=[{'date':'2026-12-24','holdings':[{'code':'2330'}]}]
        self.assertEqual(missing(required_pairs(ds),p),{'00981A':{'2026-12-24'}})
        rows=list(market_rows({'tables':[{'fields':['證券代號','收盤價'],'data':[['2330','1,000']]}]}))
        self.assertEqual(rows,[('2330','1,000')])
    def test_backup_manifest(self):
        manifest=json.loads((ROOT/'data/drive_manifest.json').read_text())
        initial=[f for f in manifest if f.get('size') and (ROOT/'archive/portfolio'/f.get('archive_name',f['name'])).exists()]
        self.assertGreaterEqual(len(initial),295)
if __name__=='__main__':unittest.main()
