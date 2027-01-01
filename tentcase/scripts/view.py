#!/usr/bin/env python3
"""試し片を、角度を切り替えて回して見られる 1 枚の HTML にする。usage: view.py OUT.html"""
import base64
import json
import math
import sys

import numpy as np
import trial as T
from build123d import Pos


def mesh(s, ox=0.0, oz=0.0):
    v, f = s.tessellate(0.05, 0.25)
    p = np.array([tuple(q) for q in v])[np.array(f)].reshape(-1, 3) - (ox, 0, oz)
    return base64.b64encode((p * 100).round().astype("<i2").tobytes()).decode()


data = {
    "body": mesh(T.frame()),
    "legs": [mesh(Pos(0, i * T.PITCH, 0) * T.leg(g), T.HX, T.PZ) for i, g in enumerate(T.GAPS)],
    "arms": [mesh(Pos(0, i * T.PITCH, 0) * T.arm(g), T.HX + T.ARM_X, T.PZ) for i, g in enumerate(T.GAPS)],
    "hx": T.HX, "pz": T.PZ, "ax": T.ARM_X,
    "pose": {0: [0, 0], **{a: [T.leg_angle(a), T.seat(a)[1]] for a in T.ANGLES}},
}
HTML = """<!DOCTYPE html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>足の試し片</title>
<style>body{margin:0;background:var(--background,#fff);color:var(--foreground,#171717);font:14px/1.6 var(--font-sans,system-ui)}
#b{display:flex;gap:6px;margin-bottom:8px}button{flex:1;max-width:110px;min-height:40px;font:inherit;cursor:pointer;border:1px solid var(--border,#ccc);border-radius:8px;background:var(--background,#fff);color:inherit}
button[aria-pressed=true]{background:var(--primary,#171717);color:var(--primary-foreground,#fff)}canvas{display:block;width:100%!important;touch-action:none}</style>
<div id="b"></div><div id="v"></div>
<script type="importmap">{"imports":{"three":"https://cdn.jsdelivr.net/npm/three@0.170.0/build/three.module.js","three/addons/":"https://cdn.jsdelivr.net/npm/three@0.170.0/examples/jsm/"}}</script>
<script type="module">
import*as THREE from"three";import{OrbitControls}from"three/addons/controls/OrbitControls.js";
const D=__DATA__,v=document.getElementById("v"),r=new THREE.WebGLRenderer({antialias:true,alpha:true});v.append(r.domElement);
const s=new THREE.Scene(),c=new THREE.PerspectiveCamera(30,1.6,1,2000);c.up.set(0,0,1);c.position.set(150,-235,45);
const o=new OrbitControls(c,r.domElement);o.target.set(70,24,12);o.enableZoom=false;
s.add(new THREE.HemisphereLight(0xffffff,0x777777,2.2));const l=new THREE.DirectionalLight(0xffffff,2);l.position.set(80,-200,260);s.add(l);
const M=(b,col)=>{const i=new Int16Array(Uint8Array.from(atob(b),x=>x.charCodeAt(0)).buffer),g=new THREE.BufferGeometry();
g.setAttribute("position",new THREE.BufferAttribute(Float32Array.from(i,x=>x/100),3));g.computeVertexNormals();return new THREE.Mesh(g,new THREE.MeshStandardMaterial({color:col,roughness:.7,side:THREE.DoubleSide}))};
const G=new THREE.Group();s.add(G);const B=M(D.body,0xc4c9ce);B.material.transparent=true;B.material.opacity=.42;B.material.depthWrite=false;B.renderOrder=2;G.add(B);const L=D.legs.map(b=>M(b,0x2f7fd6)),A=D.arms.map(b=>M(b,0xe07b1a));G.add(...L,...A);
const gr=new THREE.Mesh(new THREE.PlaneGeometry(190,110),new THREE.MeshBasicMaterial({color:0x888888,transparent:true,opacity:.18,side:THREE.DoubleSide}));gr.position.set(65,24,-.1);s.add(gr);
const draw=()=>r.render(s,c);o.addEventListener("change",draw);
function set(a){const[p,q]=D.pose[a];G.rotation.y=-a*Math.PI/180;L.forEach(m=>{m.position.set(D.hx,0,D.pz);m.rotation.y=p});
A.forEach(m=>{m.position.set(D.hx+D.ax*Math.cos(p),0,D.pz-D.ax*Math.sin(p));m.rotation.y=-q});
for(const e of document.getElementById("b").children)e.setAttribute("aria-pressed",e.dataset.a==a);draw()}
for(const a of[0,5,10,15]){const e=document.createElement("button");e.textContent=a?a+"°":"たたむ";e.dataset.a=a;e.onclick=()=>set(a);document.getElementById("b").append(e)}
const size=()=>{const w=v.clientWidth;r.setPixelRatio(devicePixelRatio);r.setSize(w,w/1.6);o.update();draw()};new ResizeObserver(size).observe(v);size();set(10);
</script></html>"""
open(sys.argv[1], "w").write(HTML.replace("__DATA__", json.dumps(data)))
