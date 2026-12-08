import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "eval/pilot_annotation.js"


def test_annotation_state_requires_class_identity_and_full_frame_review():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is not installed")
    program = """
const a=require(process.argv[1]);
const loaded={frame_id:'f',width:960,height:540};
const frame={id:'f',width:960,height:540,group_reviewed:true,split:'train',
 annotations:[{class:'car',object_id:'seq:1',identity_verified:true,bbox:[1,1,40,40]}]};
if(!a.completeFrame(frame,'Taha',loaded)) throw Error('valid completion failed');
a.invalidate(frame);
if(frame.complete || frame.reviewed) throw Error('edit did not revoke completion');
frame.annotations[0].class=null;
if(a.completeFrame(frame,'Taha',loaded)) throw Error('unresolved class completed');
frame.annotations[0].class='motorcycle';
frame.annotations[0].identity_verified=false;
if(a.canComplete(frame,'Taha',loaded)) throw Error('unverified identity completed');
frame.annotations[0].identity_verified=true;
frame.annotations[0].bbox=[0,0,NaN,10];
if(a.canComplete(frame,'Taha',loaded)) throw Error('NaN box completed');
frame.annotations[0].bbox=[0,0,961,10];
if(a.canComplete(frame,'Taha',loaded)) throw Error('outside box completed');
frame.annotations[0].bbox=[1,1,40,40];
if(a.canComplete(frame,'',loaded)) throw Error('missing reviewer completed');
console.log(JSON.stringify({ok:true}));
"""
    response = subprocess.run([node, "-e", program, str(JS)], capture_output=True, text=True)
    assert response.returncode == 0, response.stderr
    assert json.loads(response.stdout)["ok"]


def test_offline_annotation_page_has_explicit_export_and_autosave():
    html = (ROOT / "eval/pilot_annotation.html").read_text(encoding="utf-8")
    js = JS.read_text(encoding="utf-8")
    assert "<canvas" in html and 'id="export"' in html
    assert 'src="http' not in html and 'href="http' not in html
    save = js[js.index("function autosave(") : js.index("function exportJSON(")]
    assert "localStorage" in save and ".click()" not in save
    assert 'getElementById("export").addEventListener("click", exportJSON)' in js
    assert "innerHTML" not in js


def test_completion_requires_current_image_and_explicit_reopen():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is not installed")
    program = """
const a=require(process.argv[1]);
const f={id:'f1',width:100,height:100,group_reviewed:true,split:'train',annotations:[]};
const loaded={frame_id:'f1',width:100,height:100};
if(a.completeFrame(f,'Taha')) throw Error('unloaded completed');
if(a.completeFrame(f,'Taha',{...loaded,frame_id:'old'})) throw Error('stale image completed');
if(a.completeFrame(f,'Taha',{...loaded,width:1})) throw Error('wrong dimensions completed');
f.excluded=true;
if(a.completeFrame(f,'Taha',loaded)) throw Error('excluded completed');
f.excluded=false; f.ignored_regions=[[0,0,10,10]];
if(a.completeFrame(f,'Taha',loaded)) throw Error('ignored region silently accepted');
f.ignored_regions_reviewed=true;
if(!a.completeFrame(f,'Taha',loaded)) throw Error('valid review rejected');
a.invalidate(f);
if(f.ignored_regions_reviewed) throw Error('old attestation retained');
"""
    result = subprocess.run([node, "-e", program, str(JS)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("saved_work", [False, True])
def test_browser_handlers_guard_loading_exclusion_and_storage_failure(saved_work):
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is not installed")
    program = r"""
const vm=require('node:vm'),fs=require('node:fs');
class Element {
  constructor(){this.checked=false;this.disabled=false;this.value='';this.children=[];this.textContent='';}
  append(x){this.children.push(x);} replaceChildren(){this.children=[];}
  addEventListener(name,fn){this[name]=fn;} querySelectorAll(){return this.children;}
}
const elements={},get=id=>elements[id] ||=new Element();
get('canvas').getContext=()=>new Proxy({}, {get:()=>()=>{}});
const images=[];class Image {constructor(){images.push(this);}}
const f=id=>({id,width:100,height:100,sequence_id:'seq',frame:0,image:'images/'+id+'.jpg',
 group_reviewed:true,split:'train',annotations:[],ignored_regions:[]});
const data={dataset_id:'test',frames:[f('f1'),f('f2')]};
const saved={...data,classes:['car','bus','truck','motorcycle'],last_reviewer:'saved-person'};
const context={window:{PILOT_DATA:data},Image,
 document:{getElementById:get,createElement:()=>new Element()},
 localStorage:{getItem:(key)=>process.argv[2]==='saved' && !key.endsWith('backup')
 ? JSON.stringify(saved):null,setItem:()=>{throw Error('quota');}},
 prompt:()=> 'ambiguous',setTimeout,process};
vm.runInNewContext(fs.readFileSync(process.argv[1],'utf8'),context);
if(process.argv[2]==='saved' && get('reviewer').value!=='saved-person')
 throw Error('saved work lost after backup quota');
get('reviewer').value='Taha';get('ack').checked=true;get('ack').onchange();
if(!get('complete').disabled)throw Error('loading image accepted');
const first=images.at(-1);first.onerror();
if(!get('complete').disabled)throw Error('failed image accepted');
first.naturalWidth=100;first.naturalHeight=100;first.onload();
if(get('complete').disabled)throw Error('loaded image rejected');
get('exclude').onclick();
if(get('ack').checked || !get('complete').disabled)throw Error('exclusion retained ack');
get('ack').checked=true;get('ack').onchange();get('complete').onclick();
if(!get('progress').textContent.includes('0 / 2'))throw Error('excluded frame completed');
get('reopen').onclick();
if(get('ack').checked)throw Error('reopen retained ack');
get('ack').checked=true;get('ack').onchange();get('complete').onclick();
if(!get('message').textContent.includes('JSON'))throw Error('storage warning lost');
get('next').onclick();
first.onload();get('ack').checked=true;get('ack').onchange();
if(!get('complete').disabled)throw Error('stale onload enabled new frame');
const second=images.at(-1);second.naturalWidth=50;second.naturalHeight=100;second.onload();
if(!get('complete').disabled)throw Error('bad dimensions accepted');
"""
    result = subprocess.run(
        [node, "-e", program, str(JS), "saved" if saved_work else "empty"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
