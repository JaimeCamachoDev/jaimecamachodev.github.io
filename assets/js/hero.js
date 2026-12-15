// Fondo de la portada: un shader de fragmentos (ruido deformado + partículas) en WebGL.
// Si no hay WebGL se queda el degradado CSS de .hero::before. Sin dependencias.
(function () {
  "use strict";

  var lienzo = document.querySelector(".hero-fondo");
  if (!lienzo) return;
  var gl = null;
  try { gl = lienzo.getContext("webgl", { antialias: false, alpha: false, powerPreference: "low-power" }); } catch (e) {}
  if (!gl) return;

  var VERT = "attribute vec2 p; void main(){ gl_Position = vec4(p, 0.0, 1.0); }";
  var FRAG = [
    "precision mediump float;",
    "uniform vec2 u_res; uniform float u_t; uniform vec3 u_fondo; uniform vec3 u_a; uniform vec3 u_b; uniform float u_fuerza;",
    "float hash(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }",
    "float ruido(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);",
    "  return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y); }",
    "float fbm(vec2 p){ float v = 0.0, a = 0.5; for (int i = 0; i < 5; i++){ v += a * ruido(p); p = p * 2.02 + vec2(13.1, 7.7); a *= 0.5; } return v; }",
    "void main(){",
    "  vec2 uv = gl_FragCoord.xy / u_res;",
    "  vec2 p = (gl_FragCoord.xy - 0.5 * u_res) / u_res.y;",
    "  float t = u_t * 0.035;",
    // Deformación de dominio: el ruido se desplaza con otro ruido
    "  vec2 q = vec2(fbm(p * 1.5 + t), fbm(p * 1.5 - t + 4.2));",
    "  float n = fbm(p * 1.9 + 2.4 * q + vec2(t * 0.6, -t * 0.4));",
    "  float nube = smoothstep(0.38, 0.92, n);",
    "  vec3 tinta = mix(u_a, u_b, clamp(q.x * 1.5 - 0.15, 0.0, 1.0));",
    // El texto va a la izquierda: ahí el fondo se apaga
    "  float zona = smoothstep(0.05, 0.8, uv.x) * (0.45 + 0.55 * uv.y);",
    "  vec3 c = mix(u_fondo, tinta, nube * zona * u_fuerza);",
    // Partículas que parpadean
    "  vec2 g = gl_FragCoord.xy / (u_res.y / 70.0);",
    "  vec2 id = floor(g); vec2 f = fract(g) - 0.5; float h = hash(id);",
    "  vec2 desp = (vec2(hash(id + 1.7), hash(id + 9.3)) - 0.5) * 0.7;",
    "  float punto = step(0.93, h) * smoothstep(0.09, 0.0, length(f - desp)) * (0.45 + 0.55 * sin(u_t * 1.3 + h * 50.0));",
    "  c += tinta * punto * zona * u_fuerza * 1.6;",
    "  gl_FragColor = vec4(c, 1.0);",
    "}"
  ].join("\n");

  function compilar(tipo, codigo) {
    var s = gl.createShader(tipo);
    gl.shaderSource(s, codigo); gl.compileShader(s);
    return gl.getShaderParameter(s, gl.COMPILE_STATUS) ? s : null;
  }
  var vs = compilar(gl.VERTEX_SHADER, VERT), fs = compilar(gl.FRAGMENT_SHADER, FRAG);
  if (!vs || !fs) return;
  var prog = gl.createProgram();
  gl.attachShader(prog, vs); gl.attachShader(prog, fs); gl.linkProgram(prog);
  if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) return;
  gl.useProgram(prog);

  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  var pos = gl.getAttribLocation(prog, "p");
  gl.enableVertexAttribArray(pos);
  gl.vertexAttribPointer(pos, 2, gl.FLOAT, false, 0, 0);
  var u = {};
  ["u_res", "u_t", "u_fondo", "u_a", "u_b", "u_fuerza"].forEach(function (n) { u[n] = gl.getUniformLocation(prog, n); });

  // Colores del tema: se leen de las variables CSS
  function color(nombre) {
    var v = getComputedStyle(document.documentElement).getPropertyValue(nombre).trim();
    var m = /^#([0-9a-f]{6})$/i.exec(v);
    if (!m) return [0.5, 0.5, 0.5];
    var n = parseInt(m[1], 16);
    return [(n >> 16 & 255) / 255, (n >> 8 & 255) / 255, (n & 255) / 255];
  }
  function tema() {
    var claro = document.documentElement.getAttribute("data-tema") === "claro";
    gl.uniform3fv(u.u_fondo, color("--fondo"));
    gl.uniform3fv(u.u_a, color("--marca"));
    gl.uniform3fv(u.u_b, color("--marca-2"));
    gl.uniform1f(u.u_fuerza, claro ? 0.32 : 0.62);
  }

  // Se pinta a resolución reducida: es un fondo difuso y así apenas cuesta
  function medir() {
    var w = Math.max(1, Math.round(lienzo.clientWidth * 0.6));
    var h = Math.max(1, Math.round(lienzo.clientHeight * 0.6));
    if (lienzo.width !== w || lienzo.height !== h) { lienzo.width = w; lienzo.height = h; }
    gl.viewport(0, 0, w, h);
    gl.uniform2f(u.u_res, w, h);
  }

  var quieto = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var visible = true, ultimo = 0, pendiente = 0;
  function pintar(ms) {
    gl.uniform1f(u.u_t, ms / 1000 + 40);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
  function cuadro(ms) {
    pendiente = 0;
    if (!visible || document.hidden) return;
    if (ms - ultimo > 32) { ultimo = ms; pintar(ms); }   // ~30 fps
    pendiente = requestAnimationFrame(cuadro);
  }
  function arrancar() {
    if (quieto) { pintar(0); return; }
    if (!pendiente) pendiente = requestAnimationFrame(cuadro);
  }

  tema(); medir(); pintar(0);
  lienzo.classList.add("listo");
  arrancar();

  window.addEventListener("resize", function () { medir(); if (quieto) pintar(0); });
  document.addEventListener("tema", function () { tema(); if (quieto) pintar(0); });
  document.addEventListener("visibilitychange", arrancar);
  if ("IntersectionObserver" in window) {
    new IntersectionObserver(function (e) { visible = e[0].isIntersecting; arrancar(); }).observe(lienzo);
  }
})();
