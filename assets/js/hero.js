// Fondo de la portada: un shader de fragmentos (ruido deformado + partículas) en WebGL.
// El humo reacciona al puntero: su rastro reciente empuja, arrastra y arremolina el ruido.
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
    "uniform vec3 u_p[6]; uniform vec2 u_v[6];",
    "float hash(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }",
    "float ruido(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);",
    "  return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y); }",
    "float fbm(vec2 p){ float v = 0.0, a = 0.5; for (int i = 0; i < 5; i++){ v += a * ruido(p); p = p * 2.02 + vec2(13.1, 7.7); a *= 0.5; } return v; }",
    "void main(){",
    "  vec2 uv = gl_FragCoord.xy / u_res;",
    "  vec2 p = (gl_FragCoord.xy - 0.5 * u_res) / u_res.y;",
    "  float t = u_t * 0.035;",
    // Rastro del puntero: cada punto (posición + fuerza) desplaza el dominio del ruido.
    // Muestrear «desde atrás» hace que el humo parezca empujado hacia fuera y arrastrado.
    "  vec2 d = vec2(0.0); float calor = 0.0;",
    "  for (int i = 0; i < 6; i++){",
    "    vec2 r = p - u_p[i].xy;",
    "    float w = u_p[i].z * exp(-dot(r, r) * 11.0);",
    "    d += w * (u_v[i] * 0.55 + r * 1.1 + vec2(-r.y, r.x) * 1.6);",
    "    calor += w;",
    "  }",
    "  calor = min(calor, 1.0);",
    "  p -= d * 0.42;",
    // Deformación de dominio: el ruido se desplaza con otro ruido
    "  vec2 q = vec2(fbm(p * 1.5 + t), fbm(p * 1.5 - t + 4.2));",
    "  float n = fbm(p * 1.9 + 2.4 * q + vec2(t * 0.6, -t * 0.4));",
    "  float nube = smoothstep(0.38 - 0.14 * calor, 0.92, n);",
    "  vec3 tinta = mix(u_a, u_b, clamp(q.x * 1.5 - 0.15, 0.0, 1.0));",
    // El texto va a la izquierda: ahí el fondo se apaga
    "  float zona = smoothstep(0.05, 0.8, uv.x) * (0.45 + 0.55 * uv.y);",
    // Cerca del puntero el humo asoma un poco, también sobre la zona del texto
    "  zona = min(1.0, zona + calor * 0.22);",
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
  ["u_res", "u_t", "u_fondo", "u_a", "u_b", "u_fuerza", "u_p[0]", "u_v[0]"].forEach(function (n) { u[n] = gl.getUniformLocation(prog, n); });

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

  // Rastro del puntero: 6 puntos en el mismo espacio que «p» del shader (alto = 1, centro = 0).
  // Cada uno guarda posición, fuerza (se apaga sola) y la velocidad que llevaba el puntero.
  var N = 6, VIDA = 1.1;
  var puntos = new Float32Array(N * 3), vels = new Float32Array(N * 2);
  var cabeza = 0, activo = false, previo = null;
  function alMover(e) {
    var caja = lienzo.getBoundingClientRect();
    if (!caja.width || !caja.height) return;
    var x = ((e.clientX - caja.left) / caja.width - 0.5) * (caja.width / caja.height);
    var y = 0.5 - (e.clientY - caja.top) / caja.height;
    var ahora = e.timeStamp || performance.now();
    if (!previo || ahora - previo.t > 250) { previo = { x: x, y: y, t: ahora }; return; }   // primer contacto: solo se anota
    var dt = Math.max(8, ahora - previo.t) / 1000;
    var vx = (x - previo.x) / dt, vy = (y - previo.y) / dt;
    var rapidez = Math.sqrt(vx * vx + vy * vy);
    if (rapidez > 4) { vx *= 4 / rapidez; vy *= 4 / rapidez; rapidez = 4; }
    previo = { x: x, y: y, t: ahora };
    // Punto nuevo cuando el puntero se ha alejado del último; si no, se refresca ese
    var cx = puntos[cabeza * 3], cy = puntos[cabeza * 3 + 1];
    var lejos = (x - cx) * (x - cx) + (y - cy) * (y - cy) > 0.012;
    if (lejos || puntos[cabeza * 3 + 2] < 0.05) cabeza = (cabeza + 1) % N;
    var fuerza = Math.min(1, 0.3 + rapidez * 0.35);
    puntos[cabeza * 3] = x; puntos[cabeza * 3 + 1] = y;
    puntos[cabeza * 3 + 2] = Math.max(puntos[cabeza * 3 + 2], fuerza);
    vels[cabeza * 2] = vx * 0.25; vels[cabeza * 2 + 1] = vy * 0.25;
    activo = true;
    arrancar();
  }
  function avanzarRastro(dt) {
    var queda = false, k = Math.exp(-dt / VIDA);
    for (var i = 0; i < N; i++) {
      // El punto sigue un poco con su inercia mientras se apaga
      puntos[i * 3] += vels[i * 2] * dt * 0.35; puntos[i * 3 + 1] += vels[i * 2 + 1] * dt * 0.35;
      puntos[i * 3 + 2] *= k;
      if (puntos[i * 3 + 2] > 0.004) queda = true; else puntos[i * 3 + 2] = 0;
    }
    activo = queda;
  }

  function pintar(ms) {
    gl.uniform1f(u.u_t, ms / 1000 + 40);
    gl.uniform3fv(u["u_p[0]"], puntos);
    gl.uniform2fv(u["u_v[0]"], vels);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
  function cuadro(ms) {
    pendiente = 0;
    if (!visible || document.hidden) return;
    // ~30 fps en reposo; con el rastro activo, a la frecuencia de la pantalla
    if (activo || ms - ultimo > 32) {
      if (activo) avanzarRastro(Math.min(0.1, (ms - ultimo) / 1000));
      ultimo = ms; pintar(ms);
    }
    pendiente = requestAnimationFrame(cuadro);
  }
  function arrancar() {
    if (quieto) { pintar(0); return; }
    if (!pendiente) pendiente = requestAnimationFrame(cuadro);
  }

  tema(); medir(); pintar(0);
  lienzo.classList.add("listo");
  arrancar();

  // Con «reducir movimiento» el fondo queda fijo y no reacciona
  if (!quieto && window.PointerEvent) {
    lienzo.parentNode.addEventListener("pointermove", alMover, { passive: true });
    lienzo.parentNode.addEventListener("pointerleave", function () { previo = null; }, { passive: true });
  }

  window.addEventListener("resize", function () { medir(); if (quieto) pintar(0); });
  document.addEventListener("tema", function () { tema(); if (quieto) pintar(0); });
  document.addEventListener("visibilitychange", arrancar);
  if ("IntersectionObserver" in window) {
    new IntersectionObserver(function (e) { visible = e[0].isIntersecting; arrancar(); }).observe(lienzo);
  }
})();
