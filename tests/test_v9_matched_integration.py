"""Execute only audited math/report functions with synthetic stubs, no legacy imports."""
import ast
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts/v9"))
import matched_comparison as MC

class TestIntegration(unittest.TestCase):
    def setUp(self):
        dates=pd.date_range("2020-01-01",periods=183,freq="D",tz="UTC")
        self.b=SimpleNamespace(ore=pd.DataFrame({"close": np.arange(183)+100.},index=dates))
        n=len(dates)-1
        self.S0=np.full((n,1),.9); self.P0=np.full((n,1),.7)
        self.S1=np.column_stack([np.full(n,.9),np.full(n,.1)])
        self.P1=np.column_stack([np.full(n,.8),np.full(n,.6)])
        self.s0=pd.DataFrame({"nome":["A su prezzo, a 1 giorni, M"],"h":[1]})
        self.s1=pd.DataFrame({"nome":["A su prezzo e notizie, a 1 giorni, M","A su solo notizie, a 2 giorni, M"],"h":[1,2]})
        def carica(path,group):
            return (self.P0,self.S0,self.s0) if group=="ml" else (self.P1,self.S1,self.s1)
        class Stub:
            def __init__(self,*args,**kw): pass
            def prepara(self,m): self.n=len(m)
            def blocco(self,m): return (self.n,)
        self.ns={"B":SimpleNamespace(DA=dates[0],FINE=dates[-1],SEME=123,Banco=object),
                 "np":np,"pd":pd,"Path":Path,"Q":SimpleNamespace(carica=carica,MODI=[0,1]),
                 "FO":SimpleNamespace(Probabilita=Stub),"E":SimpleNamespace(settimane=lambda p:slice(0,26)),
                 "COPPIE":[("prezzo","prezzo e notizie")],"PEZZI":["periodo"],
                 "BORDI":(0,.025,.05,.1,.15,.2,.50001),"GRUPPI":{"ml":"ml"},
                 "_abilita":lambda n,b,p:(np.zeros(n),np.zeros(n))}
        for name in ("valid_probability","realized_return","binary_up","paired_losses","finite_mean","full_weeks","block_interval"):
            self.ns[name]=getattr(MC,name)
        tree=ast.parse((ROOT/"scripts/v9/confronti.py").read_text())
        wanted={"blocchi","sicurezza","notizie","notizie_per_modello"}
        nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in wanted]
        assert len(nodes)==4
        exec(compile(ast.Module(body=nodes,type_ignores=[]),"<reviewed synthetic functions>","exec"),self.ns)

    def test_only_news_matching_baseline_sign(self):
        result=self.ns["notizie"](self.b,Path("unused"))
        row=result[result["con"]=="solo notizie"].iloc[0]
        self.assertAlmostEqual(row["brier_in_piu"],-.65,places=10)
        self.assertEqual(row["modelli_con_supporto_comune"],1)
        self.assertEqual(row["coppie_esito_valide"],181)
        self.assertEqual(row["settimane_complete"],25)

    def test_per_model_common_support(self):
        self.P0[0,0]=np.nan;self.P1[1,0]=np.nan
        result=self.ns["notizie_per_modello"](self.b,Path("unused"))
        self.assertEqual(result.iloc[0]["coppie_esito_valide periodo"],180)
        self.assertAlmostEqual(result.iloc[0]["senza_notizie periodo"],.08)
        self.assertAlmostEqual(result.iloc[0]["con_notizie periodo"],.03)

    def test_reject_twins_horizon_mismatch(self):
        self.s0.loc[0,"h"]=2
        with self.assertRaises(ValueError):
            self.ns["notizie"](self.b,Path("unused"))

    def test_confidence_does_not_count_invalid(self):
        self.P0[0,0]=1.01;self.P0[1,0]=-.01;self.P0[2,0]=np.nan;self.P0[3,0]=.5
        result=self.ns["sicurezza"](self.b,Path("unused"))
        self.assertEqual(int(result["previsioni"].sum()),178)
        self.assertTrue((result["probabilita_non_valide"]==3).all())
        self.assertTrue((result["neutrali"]==1).all())

if __name__=="__main__": unittest.main()
