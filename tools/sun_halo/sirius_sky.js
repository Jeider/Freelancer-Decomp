const $ = id=>document.getElementById(id);
function fail(message) {
    $('failure').hidden=false;
    $('failure').textContent=message;
    document.title='Ошибка шейдера';
}
window.onerror=(msg,url,line)=>fail(msg+' · '+line);
const canvas=$('space'), gl=canvas.getContext('webgl2',{alpha:false,antialias:false});
if(!gl) throw Error('Для просмотра нужен WebGL 2.');
const assets=/*SIRIUS_ASSETS*/;
const bytes=data=>Uint8Array.from(atob(data),c=>c.charCodeAt(0));
function program(vs,ps){
    const pr=gl.createProgram();
    for(const [kind,text] of [[gl.VERTEX_SHADER,vs],[gl.FRAGMENT_SHADER,ps]]){
        const shader=gl.createShader(kind);
        gl.shaderSource(shader,'#version 300 es\nprecision highp float;\n'+text);
        gl.compileShader(shader);
        if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(shader));
        gl.attachShader(pr,shader);
    }
    gl.linkProgram(pr);
    if(!gl.getProgramParameter(pr,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(pr));
    return pr;
}
const full=`out vec2 UV;
void main(){
    vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);
    UV=p;gl_Position=vec4(p*2.-1.,0.,1.);
}`;
const nebula=program(`
layout(location=0) in vec3 position;
layout(location=1) in vec2 uv;
layout(location=2) in vec3 colour;
uniform vec2 lens;
out vec2 UV;
out vec3 weight;
void main(){
    gl_Position=vec4(vec2(-position.z,position.y)*lens,0.,-position.x);
    UV=vec2(uv.x,1.-uv.y);
    weight=colour;
}`,`
uniform sampler2D clouds;
in vec2 UV;
in vec3 weight;
out vec4 frag;
void main(){frag=vec4(texture(clouds,UV).bgr*weight*0.68,1.);}`);
const stars=program(full,`
in vec2 UV;
uniform vec2 size;
out vec4 frag;
vec3 hash(vec2 p){
    vec3 h=fract(p.xyx*vec3(.1031,.1030,.0973));
    h+=dot(h,h.yxz+33.33);
    return fract((h.xxy+h.yzz)*h.zyx);
}
vec3 layer(vec2 p,float width){
    vec2 cell=p/width;
    vec3 n=hash(floor(cell));
    vec2 d=(fract(cell)-.15-n.xy*.70)*width;
    float u=dot(d,d);
    float luminosity=.08+.90*pow(n.z,12.);
    float shine=exp(-u/(.38+luminosity*1.25))+.06*luminosity*exp(-u*.075);
    return mix(vec3(.57,.74,1.),vec3(1.,.88,.75),n.y)*luminosity*shine;
}
void main(){
    vec2 p=(UV-.5)*size;
    frag=vec4(vec3(.009,.014,.032)+layer(p,23.)+layer(p+36.,41.),1.);
}`);
const meshes=assets.sky.map(model=>{
    const vertices=new Float32Array(bytes(model.stream).buffer);
    const vao=gl.createVertexArray();
    gl.bindVertexArray(vao);
    gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER,vertices,gl.STATIC_DRAW);
    for(const [loc,count,offset] of [[0,3,0],[1,2,12],[2,3,20]]){
        gl.enableVertexAttribArray(loc);
        gl.vertexAttribPointer(loc,count,gl.FLOAT,false,32,offset);
    }
    const image=gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D,image);
    gl.texImage2D(gl.TEXTURE_2D,0,gl.RGB8,1024,1024,0,gl.RGB,gl.UNSIGNED_BYTE,bytes(model.tga));
    gl.generateMipmap(gl.TEXTURE_2D);
    return {image,vao,count:vertices.length/8};
});
gl.bindVertexArray(null);
const sky=gl.createTexture(), buffer=gl.createFramebuffer();
gl.activeTexture(gl.TEXTURE1);
gl.bindTexture(gl.TEXTURE_3D,gl.createTexture());
gl.texImage3D(gl.TEXTURE_3D,0,gl.RGBA8,64,64,64,0,gl.RGBA,gl.UNSIGNED_BYTE,bytes(assets.cells));
gl.texParameteri(gl.TEXTURE_3D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);
gl.activeTexture(gl.TEXTURE0);
const loc=(pr,name)=>gl.getUniformLocation(pr,name);
let w,h;
function drawSky(){
    const ratio=Math.min(devicePixelRatio,1.6,2000/canvas.clientWidth);
    w=canvas.width=Math.max(1,Math.round(canvas.clientWidth*ratio));
    h=canvas.height=Math.max(1,Math.round(canvas.clientHeight*ratio));
    gl.viewport(0,0,w,h);
    gl.bindTexture(gl.TEXTURE_2D,sky);
    gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA8,w,h,0,gl.RGBA,gl.UNSIGNED_BYTE,null);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);
    gl.bindFramebuffer(gl.FRAMEBUFFER,buffer);
    gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,sky,0);
    if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE)throw Error('Ошибка фона');
    gl.bindTexture(gl.TEXTURE_2D,null);
    gl.useProgram(stars);
    gl.uniform2f(loc(stars,'size'),w,h);
    gl.drawArrays(gl.TRIANGLES,0,3);
    gl.useProgram(nebula);
    gl.uniform2f(loc(nebula,'lens'),h/(w*.5),2.);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE,gl.ONE);
    for(const mesh of meshes){
        gl.bindTexture(gl.TEXTURE_2D,mesh.image);
        gl.bindVertexArray(mesh.vao);
        gl.drawArrays(gl.TRIANGLES,0,mesh.count);
    }
    gl.disable(gl.BLEND);
    gl.bindVertexArray(null);
    gl.bindFramebuffer(gl.FRAMEBUFFER,null);
    gl.bindTexture(gl.TEXTURE_2D,sky);
}
