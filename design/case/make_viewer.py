"""Write viewer.html, a 3D view of the assembly that needs no internet.

Run:  python make_viewer.py <output folder>
"""

import base64
import json
import sys
from pathlib import Path

import numpy as np
import trimesh

out = Path(sys.argv[1])
# file name start: (label, colour, lift when pulled apart)
KINDS = {
    "base": ("Base", "#59637a", 0),
    "bought_battery": ("Battery", "#a9bfd4", 22),
    "tray": ("Tray", "#d8c295", 42),
    "bought_charger": ("Charger board", "#3f86e0", 58),
    "bought_sensing_board": ("Sensing board (RP2350)", "#2f5fc0", 58),
    "bought_led": ("Side light", "#ffffff", 58),
    "bought_radio_board": ("Radio board (ESP32-C3)", "#3a3f47", 58),
    "bought_antenna": ("Antenna", "#e04545", 58),
    "bought_tact": ("Pairing switch", "#9a9a9a", 58),
    "bought_power_switch": ("Power switch", "#9a9a9a", 58),
    "button": ("Pairing button", "#f08c2e", 74),
    "window": ("Light window", "#ff4455", 74),
    "lid": ("Lid", "#6d7a94", 90),
    "bought_screw": ("Screws", "#c4c4c4", 110),
    "bought_socket": ("Body cord sockets", "#d4ac2b", 0),
    "bought_nut": ("Nuts", "#a5a5a5", 0),
    "bought_front_end": ("Blade signal parts", "#4fae6a", 0),
}

parts = []
for key, (label, colour, lift) in KINDS.items():
    files = sorted((out / "assembled").glob(f"{key}*.stl"))
    tri = np.concatenate([trimesh.load(f).triangles for f in files]).astype(np.float32)
    tri -= np.float32([24.5, 32.0, 9.0])
    out_y = -26 if key == "bought_socket" else 0
    data = base64.b64encode(tri.tobytes()).decode()
    parts.append(
        {
            "key": key,
            "label": label,
            "colour": colour,
            "lift": lift,
            "outY": out_y,
            "data": data,
        }
    )

WIRES = {
    "Battery +, charger": ("#e02020", ["battery_plus", "charger_to_switch"]),
    "Switched power": ("#ff7a1a", ["switch_to_sensing_5V", "sensing_to_radio_5V"]),
    "Ground": ("#15181d", ["battery_minus", "ground_sensing", "ground_radio", "front_end_ground"]),
    "Lamé wire": ("#1f8f4d", ["lame_A"]),
    "Blade wires": ("#8a3fd1", ["blade_B", "blade_C"]),
    "Blade signal": ("#3aa0ff", ["drive_GP14", "sense_GP26", "bias_3V3"]),
    "Data": ("#e8c21a", ["data_RP_to_ESP", "data_ESP_to_RP"]),
    "Button wires": ("#c9c9c9", ["button_1", "button_2"]),
}
for label, (colour, files) in WIRES.items():
    tri = np.concatenate([trimesh.load(out / "wires" / f"{f}.stl").triangles for f in files]).astype(np.float32)
    tri -= np.float32([24.5, 32.0, 9.0])
    data = base64.b64encode(tri.tobytes()).decode()
    parts.append({"key": "wire", "label": label, "colour": colour, "lift": 45, "outY": 0, "data": data})

HTML = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Fencer back box</title>
<style>
html,body{margin:0;height:100%;background:#eef1f5;color:#1c2330;font:14px system-ui,sans-serif;overflow:hidden}
canvas{width:100%;height:100%;display:block;touch-action:none;cursor:grab}
#ui{position:absolute;left:12px;top:12px;background:#fffffff0;border-radius:8px;padding:12px;width:210px;max-height:calc(100% - 48px);overflow:auto}
h1{font-size:15px;margin:0 0 8px} label{display:flex;gap:8px;align-items:center;padding:2px 0}
input[type=range]{width:100%} button{font:inherit;margin:6px 6px 6px 0;padding:4px 10px}
i{width:12px;height:12px;border-radius:3px;border:1px solid #0003;flex:none}
#help{margin-top:8px;color:#566}
</style></head><body><canvas></canvas>
<div id="ui"><h1>Fencer back box</h1>
<label for="ex">Pull apart</label><input id="ex" type="range" min="0" max="1" step="0.01" value="0">
<div><button id="front">Front</button><button id="body">Body side</button><button id="usb">USB-C side</button><button id="open">Lid on / off</button></div>
<div id="list"></div><div id="help">Drag to turn, wheel to zoom, right-drag to move. Wires hide when pulled apart.</div></div>
<script>
const PARTS=__PARTS__;
const cv=document.querySelector('canvas'),gl=cv.getContext('webgl2',{antialias:true});
if(!gl)document.getElementById('help').textContent='This browser cannot show 3D (no WebGL2).';
const sh=(t,s)=>{const o=gl.createShader(t);gl.shaderSource(o,s);gl.compileShader(o);if(!gl.getShaderParameter(o,gl.COMPILE_STATUS))throw gl.getShaderInfoLog(o);return o};
const pr=gl.createProgram();
gl.attachShader(pr,sh(gl.VERTEX_SHADER,`#version 300 es
in vec3 p;uniform vec3 off,pan;uniform mat3 R;uniform float dist,asp;out vec3 v;
void main(){v=R*(p+off)+pan;float z=dist-v.z,f=3.2;gl_Position=vec4(v.x*f/asp,v.y*f,(z*(3000.+10.)-2.*3000.*10.)/(3000.-10.),z);}`));
gl.attachShader(pr,sh(gl.FRAGMENT_SHADER,`#version 300 es
precision highp float;in vec3 v;uniform vec3 col;out vec4 o;
void main(){vec3 n=normalize(cross(dFdx(v),dFdy(v)));if(n.z<0.)n=-n;
float a=max(dot(n,normalize(vec3(.35,.6,.75))),0.),b=max(dot(n,normalize(vec3(-.7,-.2,.5))),0.);
o=vec4(col*(.38+.62*a+.22*b),1.);}`));
gl.linkProgram(pr);gl.useProgram(pr);gl.enable(gl.DEPTH_TEST);
const U=n=>gl.getUniformLocation(pr,n);
for(const q of PARTS){const b=Uint8Array.from(atob(q.data),c=>c.charCodeAt(0));q.n=b.length/12;q.on=true;
 q.vao=gl.createVertexArray();gl.bindVertexArray(q.vao);gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());
 gl.bufferData(gl.ARRAY_BUFFER,b,gl.STATIC_DRAW);gl.bindAttribLocation(pr,0,'p');const l=gl.getAttribLocation(pr,'p');
 gl.enableVertexAttribArray(l);gl.vertexAttribPointer(l,3,gl.FLOAT,false,0,0);
 q.rgb=[1,3,5].map(i=>parseInt(q.colour.slice(i,i+2),16)/255);
 const L=document.createElement('label');L.innerHTML='<input type="checkbox" checked><i style="background:'+q.colour+'"></i>'+q.label;
 q.box=L.firstChild;q.box.onchange=()=>{q.on=q.box.checked;draw()};document.getElementById('list').append(L)}
let yaw=.55,tilt=-.95,dist=380,px=0,py=0,ex=0;
function draw(){const r=devicePixelRatio||1,w=cv.clientWidth*r|0,h=cv.clientHeight*r|0;
 if(cv.width!==w||cv.height!==h){cv.width=w;cv.height=h}
 const m=cv.clientWidth>520?240*r|0:0;gl.viewport(m,0,w-m,h);gl.clearColor(.933,.945,.961,1);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
 const c=Math.cos(yaw),s=Math.sin(yaw),C=Math.cos(tilt),S=Math.sin(tilt);
 gl.uniformMatrix3fv(U('R'),false,[c,C*s,S*s,-s,C*c,S*c,0,-S,C]);
 gl.uniform1f(U('dist'),dist*(1.+.7*ex));gl.uniform1f(U('asp'),(w-m)/h);gl.uniform3f(U('pan'),px,py,0);
 for(const q of PARTS){if(!q.on||(q.key==='wire'&&ex>.02))continue;gl.bindVertexArray(q.vao);gl.uniform3f(U('off'),0,q.outY*ex,(q.lift-45)*ex);
 gl.uniform3fv(U('col'),q.rgb);gl.drawArrays(gl.TRIANGLES,0,q.n)}}
let d=null;cv.oncontextmenu=e=>e.preventDefault();
cv.onpointerdown=e=>{d=[e.clientX,e.clientY,e.button||e.shiftKey];cv.setPointerCapture(e.pointerId)};
cv.onpointerup=()=>d=null;
cv.onpointermove=e=>{if(!d)return;const x=e.clientX-d[0],y=e.clientY-d[1];d[0]=e.clientX;d[1]=e.clientY;
 if(d[2]){px+=x*dist/1400;py-=y*dist/1400}else{yaw+=x*.008;tilt+=y*.008}draw()};
cv.addEventListener('wheel',e=>{e.preventDefault();dist=Math.min(1500,Math.max(90,dist*Math.exp(e.deltaY*.001)));draw()},{passive:false});
const $=i=>document.getElementById(i);
$('ex').oninput=e=>{ex=+e.target.value;draw()};
$('front').onclick=()=>{yaw=.55;tilt=-.95;px=py=0;draw()};
$('usb').onclick=()=>{yaw=1.3;tilt=-1.2;px=py=0;draw()};
$('body').onclick=()=>{yaw=.4;tilt=2.3;px=py=0;draw()};
$('open').onclick=()=>{const show=!PARTS.find(q=>q.key==='lid').on;for(const q of PARTS)if(['lid','button','window','bought_screw'].includes(q.key)){q.on=q.box.checked=show}draw()};
addEventListener('resize',draw);draw();
</script></body></html>"""
(out / "viewer.html").write_text(
    HTML.replace("__PARTS__", json.dumps(parts)), encoding="utf8"
)
print("viewer.html", (out / "viewer.html").stat().st_size // 1024, "KB")
