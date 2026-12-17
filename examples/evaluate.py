"""Repeatable synthetic smoke benchmark, not a production accuracy claim."""
import argparse
import json
import tempfile
import statistics
import time
from pathlib import Path
from raghub.main import DEMO
from raghub.storage import Store
from raghub.retrieval import Retriever
from raghub.answer import make_answer

CASES = [
 ("كم مدة الإجازة السنوية؟",0,2,"30"),
 ("متى يقدم الموظف طلب الإجازة؟",0,2,"سبعة"),
 ("ما الإجراء عند تعارض المصالح؟",0,3,"إدارة الالتزام"),
 ("ما متطلبات المصادقة متعددة العوامل؟",1,2,"الحسابات الإدارية"),
 ("كم تحفظ سجلات الدخول؟",1,2,"90"),
 ("متى تبلغ حوادث أمن المعلومات؟",1,3,"ساعة"),
 ("ما شروط طلبات الشراء التي تتجاوز 50 ألف ريال؟",2,2,"ثلاثة"),
 ("من يوافق على طلبات الشراء الكبيرة؟",2,2,"مدير المشتريات"),
 ("كيف يتم توثيق استلام المنتجات؟",2,3,"فاتورة المورد"),
 ("ما عدد أقمار كوكب زحل؟",None,None,None),
 ("ما وصفة تحضير الكنافة؟",None,None,None),
 ("كيف يتكون المطر؟",None,None,None),
 ("ما عاصمة اليابان؟",None,None,None),
 ("ما سرعة الضوء؟",None,None,None),
 ("ما الراتب الشهري للموظف؟",None,None,None),
 ("كم مدة الإجازة المرضية؟",None,None,None),
 ("ما مدة حفظ سجلات الرواتب؟",None,None,None),
]

def evaluate(mode):
    with tempfile.TemporaryDirectory() as d:
        store=Store(Path(d)/"benchmark.sqlite")
        ids=[store.add(n,t.encode())["id"] for n,t in DEMO.items()]
        rows=store.all_chunks()
        engine=Retriever(mode)
        engine.prepare(rows)
        details=[]; times=[]; ranks=[]; exact=0; attempts=0; refused=0; refusals=0
        for question,doc,location,expected in CASES:
            start=time.perf_counter()
            hits=engine.search(rows,question,5)
            result=make_answer(question,hits)
            elapsed=(time.perf_counter()-start)*1000;times.append(elapsed)
            rank=next((i for i,h in enumerate(hits,1) if doc is not None and h["doc_id"]==ids[doc] and h["location"]==location),None)
            if doc is None:
                refusals+=1;refused+=not hits
            else:
                attempts+=1;ranks.append(rank or 0);exact+=expected in result["answer"]
            details.append({"question":question,"expected_answerable":doc is not None,"status":result["status"],"rank":rank,"expected_phrase_found":expected in result["answer"] if expected else None,"latency_ms":round(elapsed,2)})
        return {"mode":mode,"corpus":"3 synthetic TXT files; page-like sections; not real policies","answerable":attempts,"unanswerable":refusals,
                "hit_at_1":sum(r==1 for r in ranks)/attempts,"hit_at_5":sum(r>0 for r in ranks)/attempts,
                "mrr_at_5":sum(1/r for r in ranks if r)/attempts,"expected_phrase_rate":exact/attempts,
                "unanswerable_refusal_rate":refused/refusals,"p50_ms":round(statistics.median(times),2),
                "p95_ms":round(sorted(times)[int(.95*(len(times)-1))],2),"details":details}
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--mode",choices=["offline","semantic"],default="offline")
    p.add_argument("--output");args=p.parse_args()
    result=json.dumps(evaluate(args.mode),ensure_ascii=False,indent=2)
    if args.output:Path(args.output).write_text(result+"\n",encoding="utf-8")
    print(result)
