/**
 * kinearc-soft3d.js - Rubber-like 3D objects that melt into each other, for pieces without cuts.
 *
 * The scene is one GLSL distance function, so a box can stretch into a pipe or merge with a ball in one movement.
 *
 * createSoft3D   the renderer: soft shadows, contact shading, motion blur, lamps, day and night
 * keys           a value that waits, moves and lands on given times
 * ring           the wobble of rubber after a hit
 * hop            0 to 1 to 0, landing on a given time
 *
 * Everything is a function of time, so frames can be drawn in any order.
 */

const EASE = {
  smooth: (k) => (k < 0.5 ? 4 * k ** 3 : 1 - (-2 * k + 2) ** 3 / 2),
  fall: (k) => k * k,
  pull: (k) => k ** 3,
  settle: (k) => 1 - (1 - k) ** 3,
  over: (k) => 1 + 2.2 * (k - 1) ** 3 + 1.2 * (k - 1) ** 2,
};
const mix = (a, b, k) => (Array.isArray(a) ? a.map((v, i) => v + (b[i] - v) * k) : a + (b - a) * k);

/** Starts at `value`; each move is [starts, lands, target, ease = "smooth"]. Numbers or arrays, moves in order of time. */
export function keys(t, value, ...moves) {
  for (const [starts, lands, target, ease = "smooth"] of moves) {
    if (!EASE[ease]) throw new Error(`Unknown ease "${ease}". Use ${Object.keys(EASE).join(", ")}.`);
    if (t <= starts) break;
    value = t >= lands ? target : mix(value, target, EASE[ease]((t - starts) / (lands - starts)));
  }
  return value;
}

/** Wobble after a hit at `at`: 0 before it, close to 1 within two frames, then it swings and fades. */
export function ring(t, at, speed = 26, fade = 8) {
  const d = t - at;
  return d <= 0 ? 0 : Math.min(1, d / 0.03) * Math.exp(-fade * d) * Math.cos(speed * d);
}

/** Height of a jump that lands at `at` and lasts `time` seconds. */
export function hop(t, at, time = 0.2) {
  const k = (t - at + time) / time;
  return k > 0 && k < 1 ? 4 * k * (1 - k) : 0;
}

const SHAPES = `
float box(vec3 p,vec3 half_,float round_){round_=min(round_,min(half_.x,min(half_.y,half_.z)));vec3 q=abs(p)-half_+round_;return length(max(q,0.))+min(max(q.x,max(q.y,q.z)),0.)-round_;}
float ball(vec3 p,float r){return length(p)-r;}
float egg(vec3 p,vec3 r){float a=length(p/r),b=length(p/(r*r));return a<.05?(a-1.)*min(r.x,min(r.y,r.z)):a*(a-1.)/b;}
float stick(vec3 p,vec3 a,vec3 b,float r){vec3 d=b-a;return length(p-a-d*clamp(dot(p-a,d)/max(dot(d,d),1e-6),0.,1.))-r;}
float ringShape(vec3 p,float radius,float thick){return length(vec2(length(p.xy)-radius,p.z))-thick;}
float melt(float a,float b,float k){float h=clamp(.5+.5*(b-a)/k,0.,1.);return mix(b,a,h)-k*h*(1.-h);}
float carve(float body,float tool,float k){return -melt(-body,tool,k);}
vec2 nearer(vec2 a,vec2 b){return a.x<b.x?a:b;}
`;

const fragment = (scene, paint, count, front) => `#version 300 es
precision highp float;out vec4 k_out;
uniform vec2 k_jitter,k_size;uniform vec3 k_camera,k_colors[${count}],k_night,k_lamp_color;uniform vec4 k_lamps[4];uniform float k_weight,k_dim,k_lens;
${SHAPES}
${scene}
${paint || "void paint(vec3 p,vec3 n,vec3 ray,float material,inout vec3 color,inout vec3 light){}"}
void main(){
 vec2 q=(gl_FragCoord.xy+k_jitter-k_size*.5)/(min(k_size.x,k_size.y)*.5);
 float cy=cos(k_camera.x),sy=sin(k_camera.x),cx=cos(k_camera.y),sx=sin(k_camera.y);
 vec3 w=-vec3(sy*cx,sx,cy*cx),eye=-w*k_camera.z,u=normalize(cross(w,vec3(0,1,0))),v=cross(u,w),ray=normalize(u*q.x+v*q.y+w*k_lens);
 float t=k_camera.z-${front.toFixed(3)};vec2 h=vec2(1.,0.);
 for(int i=0;i<150;i++){h=scene(eye+ray*t);t+=h.x*.88;if(h.x<.0007||t>k_camera.z+5.)break;}
 vec3 p=eye+ray*t;vec2 e=vec2(.0016,0);
 vec3 n=normalize(vec3(scene(p+e.xyy).x-scene(p-e.xyy).x,scene(p+e.yxy).x-scene(p-e.yxy).x,scene(p+e.yyx).x-scene(p-e.yyx).x));
 vec3 sun=normalize(vec3(-.55,.85,.9));float s=1.,k=.02+.02*fract(sin(dot(gl_FragCoord.xy+k_jitter*97.,vec2(12.9898,78.233)))*43758.5);
 for(int i=0;i<140;i++){float a=scene(p+n*.006+sun*k).x;s=min(s,8.*a/k);k+=clamp(a*.35,.008,.035);if(s<.01||k>2.6)break;}
 s=clamp(s,0.,1.);s=s*s*(3.-2.*s);
 float ao=0.;for(int i=1;i<6;i++){float r=.05*float(i);ao+=(r-scene(p+n*r).x)/float(i);}ao=clamp(1.-1.9*ao,0.,1.);
 float material=h.y;vec3 color=k_colors[clamp(int(material+.5),0,${count - 1})],light=vec3(0);
 paint(p,n,ray,material,color,light);
 float gloss=material<.5?0.:1.,direct=max(dot(n,sun),0.),wrap=max((dot(n,sun)+.45)/1.45,0.);
 vec3 sky=mix(vec3(.55,.62,.8),vec3(.95,.97,1.),n.y*.5+.5),halfway=normalize(sun-ray);
 vec3 c=color*(1.05*mix(wrap*.35,direct,.75)*s*vec3(1.,.96,.9)+sky*.5*ao);
 c+=gloss*(.22*pow(max(dot(n,halfway),0.),38.)*s);c+=color*pow(1.-max(dot(n,-ray),0.),3.)*.35*ao*gloss;
 c*=mix(vec3(1.),k_night,k_dim);
 for(int i=0;i<4;i++)if(k_lamps[i].w>0.){vec3 g=k_lamps[i].xyz-p;float r=length(g);c+=(color+.03)*k_lamp_color*k_lamps[i].w*max(dot(n,g/r)*.6+.4,0.)/(.12+r*r)*ao;}
 c+=light;c*=1.-.10*dot(q*vec2(1.,.56),q*vec2(1.,.56));
 k_out=vec4(clamp(c,0.,1.6),1.)*k_weight;}`;

const TONE = `#version 300 es
precision highp float;uniform sampler2D k_sum;out vec4 o;void main(){vec2 q=gl_FragCoord.xy;vec3 c=texelFetch(k_sum,ivec2(q),0).rgb;c=mix(c,1.-exp(-c*1.25),smoothstep(.75,1.3,max(c.r,max(c.g,c.b))));
float n=fract(52.9829189*fract(dot(q,vec2(.06711056,.00583715))))-.5;o=vec4(pow(clamp(c,0.,1.),vec3(.4545))+n/255.,1.);}`;
const VERTEX = "#version 300 es\nvoid main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);gl_Position=vec4(p*2.-1.,0,1);}";

const halton = (i, base) => {
  let f = 1, r = 0;
  for (; i; i = Math.floor(i / base)) r += (f /= base) * (i % base);
  return r;
};

/**
 * canvas   a 2D canvas that receives the finished frame, at its own width and height
 * scene    GLSL with your uniforms and `vec2 scene(vec3 p)`: distance and material number. Material 0 is the matte wall.
 * colors   one [r, g, b] per material, linear light, 0 to 1
 * paint    optional GLSL `void paint(vec3 p, vec3 n, vec3 ray, float material, inout vec3 color, inout vec3 light)`
 * samples  pictures averaged per frame, for smooth edges and motion blur
 * shutter  share of a frame the shutter is open; 0 turns the blur off
 * front    how far objects may stand in front of the centre, towards the camera
 *
 * draw(t, state) calls `state(time)` once per sample. It returns a value for every uniform of the scene, and optionally
 * camera { yaw, pitch, distance }, dim (0 day, 1 night) and lamps [[x, y, z, strength], ...] (up to 4).
 */
export function createSoft3D({ canvas, scene, colors, paint = "", samples = 8, shutter = 0.55, fps = 60, lens = 7.5, front = 2.6, night = [0.2, 0.24, 0.42], lampColor = [1, 0.3, 0.1] }) {
  const { width, height } = canvas, out = canvas.getContext("2d"), buffer = new OffscreenCanvas(width, height);
  const gl = buffer.getContext("webgl2", { antialias: false, preserveDrawingBuffer: true });
  if (!gl) throw new Error("kinearc-soft3d needs WebGL2.");
  if (!gl.getExtension("EXT_color_buffer_float")) throw new Error("kinearc-soft3d needs a GPU that can draw into float textures.");
  const program = (source) => {
    const p = gl.createProgram();
    for (const [type, text] of [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, source]]) {
      const s = gl.createShader(type);
      gl.shaderSource(s, text); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(`Scene code does not compile:\n${gl.getShaderInfoLog(s)}`);
      gl.attachShader(p, s);
    }
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    return p;
  };
  const world = program(fragment(scene, paint, colors.length, front)), tone = program(TONE);
  const put = { [gl.FLOAT]: "uniform1fv", [gl.FLOAT_VEC2]: "uniform2fv", [gl.FLOAT_VEC3]: "uniform3fv", [gl.FLOAT_VEC4]: "uniform4fv" };
  const parts = { [gl.FLOAT]: 1, [gl.FLOAT_VEC2]: 2, [gl.FLOAT_VEC3]: 3, [gl.FLOAT_VEC4]: 4 };
  const uniforms = Array.from({ length: gl.getProgramParameter(world, gl.ACTIVE_UNIFORMS) }, (_, i) => {
    const { name, type, size } = gl.getActiveUniform(world, i);
    if (!put[type]) throw new Error(`Uniform "${name}" must be a float or a vec2, vec3 or vec4.`);
    return { name: name.replace("[0]", ""), place: gl.getUniformLocation(world, name), put: put[type], count: parts[type] * size };
  });
  const sum = gl.createTexture(), frame = gl.createFramebuffer();
  gl.bindTexture(gl.TEXTURE_2D, sum); gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA16F, width, height);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
  gl.bindFramebuffer(gl.FRAMEBUFFER, frame); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, sum, 0);
  gl.viewport(0, 0, width, height);

  function draw(t, state) {
    gl.bindFramebuffer(gl.FRAMEBUFFER, frame); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
    gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE); gl.useProgram(world);
    for (let i = 0; i < samples; i++) {
      const { camera = {}, dim = 0, lamps = [], ...own } = state(t + (((i + 0.5) / samples - 0.5) * shutter) / fps);
      const values = {
        ...own, k_jitter: [halton(i + 1, 2) - 0.5, halton(i + 1, 3) - 0.5], k_size: [width, height], k_weight: 1 / samples, k_lens: lens, k_dim: dim,
        k_camera: [camera.yaw ?? 0.1, camera.pitch ?? 0.09, camera.distance ?? 7.5], k_colors: colors, k_night: night, k_lamp_color: lampColor,
        k_lamps: Array.from({ length: 4 }, (_, n) => lamps[n] ?? [0, 0, 0, 0]),
      };
      for (const u of uniforms) {
        const value = [values[u.name]].flat(2);
        if (value.length !== u.count || !value.every(Number.isFinite)) throw new Error(`state() must return ${u.count} number(s) for "${u.name}".`);
        gl[u.put](u.place, value);
      }
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    }
    gl.disable(gl.BLEND); gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.useProgram(tone); gl.drawArrays(gl.TRIANGLES, 0, 3);
    out.drawImage(buffer, 0, 0);
  }
  return { draw };
}
