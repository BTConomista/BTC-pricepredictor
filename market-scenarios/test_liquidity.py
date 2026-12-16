from datetime import datetime, timezone, date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from build_liquidity import treasury,fx,treasury_rows

class InputsTest(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.p=Path(self.temp.name)
        self.cut=datetime(2026,12,16,15,tzinfo=timezone.utc)

    def test_matched_treasury_and_decimal(self):
        a,b=self.p/"n.xml",self.p/"r.xml"
        a.write_text("<root><properties><NEW_DATE>2026-12-15T00:00:00</NEW_DATE><BC_2YEAR>4.67</BC_2YEAR><BC_10YEAR>4.84</BC_10YEAR></properties><properties><NEW_DATE>2026-12-16T00:00:00</NEW_DATE><BC_2YEAR>99</BC_2YEAR><BC_10YEAR>99</BC_10YEAR></properties></root>")
        b.write_text("<root><properties><NEW_DATE>2026-12-15T00:00:00</NEW_DATE><TC_10YEAR>2.77</TC_10YEAR></properties></root>")
        y=treasury(a,b,"202612",self.cut)
        self.assertEqual(y["observation_date"],"2026-12-15")
        self.assertEqual((float(y["nominal_10y_minus_2y_bp"]),y["nominal_10y_minus_real_10y_pp"]),(17,"2.07"))

    def test_duplicate_treasury_rejected(self):
        a=self.p/"n.xml"
        a.write_text("<root>"+2*"<properties><NEW_DATE>2026-12-15T00:00:00</NEW_DATE><BC_2YEAR>4.67</BC_2YEAR></properties>"+"</root>")
        with self.assertRaisesRegex(ValueError,"duplicate"):
            treasury_rows(a,("BC_2YEAR",))

    def test_fx_observation_release_and_quote_orientation(self):
        h=self.p/"h10.html"
        s="Release Date: December 14, 2026"
        s+="".join(f'<th id="a{c}"> Dec. {c+4} </th>' for c in range(3,8))
        for name,value in (("*EMU MEMBERS","1.0790"),("JAPAN","161.3300")):
            s+=f'<tr><th id="r1" headers="a1">{name}</th><td headers="a7 a1 r1">{value}</td></tr>'
        h.write_text(s)
        a=fx(h,("2026-12-11","2026-12-14"),"https://example.com",self.cut)
        self.assertEqual(a["usdjpy"]["unit"],"JPY per USD")
        self.assertEqual(a["eurusd"]["value"],"1.0790")
        with self.assertRaisesRegex(ValueError,"does not match"):
            fx(h,("2026-12-10","2026-12-14"),"https://example.com",self.cut)
        with self.assertRaisesRegex(ValueError,"release date mismatch"):
            fx(h,("2026-12-11","2026-12-21"),"https://example.com",self.cut)

if __name__=="__main__":
    unittest.main()
