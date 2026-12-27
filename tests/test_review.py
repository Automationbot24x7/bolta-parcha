"""Regression checks for source identity and fragile transcriptions."""
from pathlib import Path
import sys,tempfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from boltaparcha.__main__ import checked_book
from boltaparcha.convert import critical_conflicts,check_written_tails,_runaway
from boltaparcha.player import build
from boltaparcha.exam import _separate_footer
from boltaparcha.convert import ALONE,_booklet_code

def question(text):
    return dict(n=1,text=text,before="",options={"a":"Yes","b":"No"})

def review(a,b):
    return critical_conflicts(question(a),question(b))

assert review("The area is 3.45","The area is $3:45$")[0]["readings"]==["3 point 4 5","3 to 45"]
assert review("Match AABAA","Match $AAAAA$")[0]["part"]=="text"
assert not review("INR 5.6","INR 5.6")
assert not review("The ratio 1:3","In 2.3")
assert not review("In 1.2","In 1·2")
assert not review("ROAD","READ")
repeated={"text":"\n".join(f"{i}. A long reading" for i in range(32)), "stop":"length"}
three={"spots":[[1],[1],[1]]}
second={n:question(t) for n,t in enumerate(("Choose a tree","Select the odd one out","Explain the outcome"),1)}
good={"text":"\n".join(q["text"] for q in second.values()),"stop":"stop"}
assert _runaway([repeated,good],second,three)
assert not _runaway([repeated],second,three)
assert not _runaway([repeated,good],{1,2},three)
assert not _runaway([dict(repeated,stop="stop"),good],second,three)
assert not _runaway([repeated,good],second,{"spots":[[0],[1],[1]]})
code=dict(text="AA-P-MKT", options={},doubts=[dict(why=ALONE),dict(why="its number was not read")])
assert _booklet_code(code)
assert not _booklet_code(dict(code,text="5-6"))
assert not _booklet_code(dict(code,options={"a":"blue"}))
assert not _booklet_code(dict(code,doubts=[]))
prompt="Explain the method."
label="District school / Practice paper"
q=dict(text=prompt+" 8\n\n"+label+"\n8",doubts=[dict(readings=[prompt,label])])
_separate_footer(q)
assert q["text"]==prompt+"\n8" and "footer" in q["doubts"][0]["why"]
for end in (label+"\n5","two / three\n8"):
    text=prompt+" 8\n\n"+end
    q=dict(text=text)
    _separate_footer(q)
    assert q["text"]==text
def essay(n):
    season = "dry" if n == 1 else "wet"
    return dict(n=n,text=f"Explain how to store water for households in a {season} season.",options={},doubts=[])
essays = [essay(1),essay(2)]
check_written_tails(essays, "\n".join(str(q["n"])+". "+q["text"] for q in essays))
assert not any(q["doubts"] for q in essays)
check_written_tails(essays, "\n".join(str(q["n"])+". "+q["text"]+" 10" for q in essays))
assert all(q["doubts"] and q["text"].endswith("\n10") for q in essays)
a,b=question("A"),question("A")
a["options"]["b"]="HHJH"
b["options"]["b"]="HHHH"
assert critical_conflicts(a,b)[0]["part"]=="b"
x=build(dict(title="A",questions=[a]))
y=build(dict(title="A",questions=[b]))
assert x.partition('id="data">')[2][:40]!=y.partition('id="data">')[2][:40]

with tempfile.TemporaryDirectory() as d:
    data=Path(d)/"sheet.jpg"
    data.write_bytes(b"one")
    args=(str(data),str(Path(d)/"test"))
    record=checked_book(*args,object(),"patram")
    Path(record.path).touch()
    checked_book(*args,None,"patram")
    for model,content in (("different",b"one"),("patram",b"two")):
        data.write_bytes(content)
        try:checked_book(*args,None,model)
        except ValueError as e: assert "different paper" in str(e)
        else:raise AssertionError("readings leaked between documents")
print("Source binding and critical differences passed")
