// Cálculo de choques de Dopple. Lo carga fisica.py. Para compilarlo:
//   C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe /target:library /optimize+ /unsafe /platform:x64 /out:fisica.dll fisica.cs
// Impulsos en secuencia con pasos pequeños y contactos blandos, al estilo de Box2D 3.
using System; using System.Collections.Generic; using System.Runtime.InteropServices;

public static unsafe class Fisica {
  struct V { public double x, y, z; public V(double a, double b, double c) { x = a; y = b; z = c; }
    public static V operator +(V a, V b) { return new V(a.x + b.x, a.y + b.y, a.z + b.z); }
    public static V operator -(V a, V b) { return new V(a.x - b.x, a.y - b.y, a.z - b.z); }
    public static V operator *(V a, double k) { return new V(a.x * k, a.y * k, a.z * k); } }
  static double Dot(V a, V b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
  static V Cross(V a, V b) { return new V(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x); }
  static double Len(V a) { return Math.Sqrt(Dot(a, a)); }
  static V Mul(double* m, V v) { return new V(m[0] * v.x + m[1] * v.y + m[2] * v.z, m[3] * v.x + m[4] * v.y + m[5] * v.z, m[6] * v.x + m[7] * v.y + m[8] * v.z); }
  static V MulT(double* m, V v) { return new V(m[0] * v.x + m[3] * v.y + m[6] * v.z, m[1] * v.x + m[4] * v.y + m[7] * v.z, m[2] * v.x + m[5] * v.y + m[8] * v.z); }
  static V G(double* p, int i) { return new V(p[3 * i], p[3 * i + 1], p[3 * i + 2]); }
  static void S(double* p, int i, V v) { p[3 * i] = v.x; p[3 * i + 1] = v.y; p[3 * i + 2] = v.z; }

  struct Con { public int a, b; public V n, t1, t2, ra, rb, la, lb; public double sep, mn, m1, m2, jn, j1, j2, mu, vn, reb, maxj; public long id; public bool suelo; }
  struct Previo { public double jn, j1, j2; }
  static Dictionary<long, Previo> antes = new Dictionary<long, Previo>();

  [StructLayout(LayoutKind.Sequential)] public struct Datos {
    public int n, piezas, K, puntos, suelo, pasos, reset, contactos;
    public double dt, grav, margen;
    public double* x, q, v, w, im, ii, R, rebote, roce, lento, golpe;
    public byte* duerme;
    public double* planos, bola, centro, alcance, pts;
    public int* cuantos, cp, ini, choco;
  }
  [UnmanagedFunctionPointer(CallingConvention.Winapi)] delegate int Fn(Datos* d);
  static Fn guarda = Paso;
  public static int Entra(string s) { *(long*)new IntPtr(long.Parse(s)) = Marshal.GetFunctionPointerForDelegate(guarda).ToInt64(); return 1; }

  static void Matriz(double* q, double* m) { double x = q[0], y = q[1], z = q[2], w = q[3];
    m[0] = 1 - 2 * (y * y + z * z); m[1] = 2 * (x * y - z * w); m[2] = 2 * (x * z + y * w); m[3] = 2 * (x * y + z * w); m[4] = 1 - 2 * (x * x + z * z); m[5] = 2 * (y * z - x * w);
    m[6] = 2 * (x * z - y * w); m[7] = 2 * (y * z + x * w); m[8] = 1 - 2 * (x * x + y * y); }
  static void Inercia(double* R, double* i, double* s) { double* t = stackalloc double[9];
    for (int a = 0; a < 3; a++) for (int b = 0; b < 3; b++) t[3 * a + b] = R[3 * a] * i[b] + R[3 * a + 1] * i[3 + b] + R[3 * a + 2] * i[6 + b];
    for (int a = 0; a < 3; a++) for (int b = 0; b < 3; b++) s[3 * a + b] = t[3 * a] * R[3 * b] + t[3 * a + 1] * R[3 * b + 1] + t[3 * a + 2] * R[3 * b + 2]; }

  // Distancia de un punto (en el cuerpo b) a la pieza k, con su normal y el punto de la superficie más cercano
  static double Lejos(Datos* d, int k, V l, double corta, out V n, out V sup) {
    double r = d->bola[k]; n = new V(0, 1, 0); sup = l;
    if (r > 0) { V u = l - G(d->centro, k); double e = Len(u); if (e > 1e-9) n = u * (1 / e); sup = G(d->centro, k) + n * r; return e - r; }
    double* p = d->planos + 4 * d->K * k; int m = d->cuantos[k], cual = 0, fuera = 0; double h = -1e9;
    for (int i = 0; i < m; i++) { double e = p[4 * i] * l.x + p[4 * i + 1] * l.y + p[4 * i + 2] * l.z + p[4 * i + 3]; if (e > corta) return e; if (e > 0) fuera++; if (e > h) { h = e; cual = i; } }
    n = new V(p[4 * cual], p[4 * cual + 1], p[4 * cual + 2]); sup = l - n * h;
    if (fuera > 1) { V z = l;   // fuera de una esquina: la normal sale del punto más cercano
      for (int v = 0; v < 14; v++) { double g = 1e-6; int c = -1; for (int i = 0; i < m; i++) { double e = p[4 * i] * z.x + p[4 * i + 1] * z.y + p[4 * i + 2] * z.z + p[4 * i + 3]; if (e > g) { g = e; c = i; } }
        if (c < 0) break; z = z - new V(p[4 * c], p[4 * c + 1], p[4 * c + 2]) * g; }
      V u = l - z; double t = Len(u); if (t > 1e-6) { n = u * (1 / t); h = t; sup = z; } }
    return h; }

  static double Masa(Datos* d, double* I, int b, V r, V u) { if (b < 0 || d->im[b] == 0 || d->duerme[b] != 0) return 0; V c = Cross(r, u); return d->im[b] + Dot(c, Mul(I + 9 * b, c)); }
  static void Da(Datos* d, double* I, int b, V r, V j, double s) { if (b < 0 || d->im[b] == 0 || d->duerme[b] != 0) return; S(d->v, b, G(d->v, b) + j * (s * d->im[b])); S(d->w, b, G(d->w, b) + Mul(I + 9 * b, Cross(r, j)) * s); }
  static V Vel(Datos* d, int b, V r) { return b < 0 ? new V() : G(d->v, b) + Cross(G(d->w, b), r); }

  static void Resuelve(Datos* d, double* I, Con[] C, int nc, double h, bool blando, double[] x0) {
    double hz = Math.Min(30, .25 / h), om = 2 * Math.PI * hz;
    for (int i = 0; i < nc; i++) { fixed (Con* c = &C[i]) {
      double z = c->suelo ? 10 : 10, a1 = 2 * z + h * om, a2 = h * om * a1, a3 = 1 / (1 + a2);
      V pa = G(d->x, c->a) + Mul(d->R + 9 * c->a, c->la), pb = c->b < 0 ? c->lb : G(d->x, c->b) + Mul(d->R + 9 * c->b, c->lb);
      double s = Dot(pa - pb, c->n) + c->sep, sesgo = 0, km = 1, ki = 0;
      if (s > 0) sesgo = s / h; else if (blando) { sesgo = Math.Max(om / a1 * (s + .004 < 0 ? s + .004 : 0), -3.5); km = a2 * a3; ki = a3; }
      V dv = Vel(d, c->a, c->ra) - Vel(d, c->b, c->rb);
      double j = -c->mn * km * (Dot(dv, c->n) + sesgo) - ki * c->jn, nuevo = Math.Max(c->jn + j, 0); j = nuevo - c->jn; c->jn = nuevo; if (nuevo > c->maxj) c->maxj = nuevo;
      Da(d, I, c->a, c->ra, c->n, j); Da(d, I, c->b, c->rb, c->n, -j);
      dv = Vel(d, c->a, c->ra) - Vel(d, c->b, c->rb);
      double f1 = c->j1 - c->m1 * Dot(dv, c->t1), f2 = c->j2 - c->m2 * Dot(dv, c->t2), l = Math.Sqrt(f1 * f1 + f2 * f2), t = c->mu * c->jn; if (l > t) { f1 *= t / l; f2 *= t / l; }
      V g = c->t1 * (f1 - c->j1) + c->t2 * (f2 - c->j2); c->j1 = f1; c->j2 = f2; Da(d, I, c->a, c->ra, g, 1); Da(d, I, c->b, c->rb, g, -1); } } }

  static int Paso(Datos* d) { try { return Hace(d); } catch (Exception) { return -1; } }
  static int Hace(Datos* d) {
    int n = d->n, P = d->piezas; double dt = d->dt, h = dt / d->pasos; if (d->reset != 0) antes.Clear();
    var In = new double[9 * n + 1]; var cen = new V[P]; var C = new Con[256]; int nc = 0;
    fixed (double* I = In) {

      for (int b = 0; b < n; b++) { Matriz(d->q + 4 * b, d->R + 9 * b); Inercia(d->R + 9 * b, d->ii + 9 * b, I + 9 * b); d->golpe[b] = 0; d->choco[b] = 0; }
      for (int k = 0; k < P; k++) cen[k] = G(d->x, d->cp[k]) + Mul(d->R + 9 * d->cp[k], G(d->centro, k));
      // 1. Quién toca a quién
      for (int vuelta = 0; vuelta < 2; vuelta++) { nc = 0; bool alguno = false;
        for (int i = 0; i < P; i++) { int a = d->cp[i]; bool va = d->im[a] > 0 && d->duerme[a] == 0; double la = Len(G(d->v, a));
          if (d->suelo != 0 && va && cen[i].y - d->alcance[i] < d->margen + la * dt) for (int p = d->ini[i]; p < d->ini[i + 1]; p++) {
            double r = d->pts[4 * p + 3]; V w = G(d->x, a) + Mul(d->R + 9 * a, new V(d->pts[4 * p], d->pts[4 * p + 1], d->pts[4 * p + 2])); double s = w.y - r;
            if (s < d->margen + la * dt) Mete(d, I, ref C, ref nc, a, -1, w - new V(0, r, 0), new V(0, 1, 0), s, ((long)p << 24) | 0xffffff); }
          for (int k = 0; k < P; k++) { int b = d->cp[k]; if (k == i || a == b) continue; bool vb = d->im[b] > 0 && d->duerme[b] == 0; if (!va && !vb || d->im[a] == 0 && d->im[b] == 0) continue;
            if (d->bola[i] > 0 && d->bola[k] > 0 && i > k) continue;
            double m = d->margen + (la + Len(G(d->v, b))) * dt; V e = cen[i] - cen[k]; double q = d->alcance[i] + d->alcance[k] + m; if (Dot(e, e) > q * q) continue;
            double tocan = 1e9;
            for (int p = d->ini[i]; p < d->ini[i + 1]; p++) { double r = d->pts[4 * p + 3]; V w = G(d->x, a) + Mul(d->R + 9 * a, new V(d->pts[4 * p], d->pts[4 * p + 1], d->pts[4 * p + 2])), u = w - cen[k]; double z = d->alcance[k] + r + m; if (Dot(u, u) > z * z) continue;
              V no, sup; double s = Lejos(d, k, MulT(d->R + 9 * b, w - G(d->x, b)), m + r, out no, out sup) - r; if (s >= m) continue;
              V N = Mul(d->R + 9 * b, no); if (s < tocan) tocan = s; Mete(d, I, ref C, ref nc, a, b, w - N * r, N, s, ((long)p << 24) | (uint)k); }
            if (tocan < .02) { for (int l = 0; l < 2; l++) { int z = l == 0 ? a : b, o = l == 0 ? b : a; if (d->im[z] > 0 && d->duerme[z] != 0 && Len(G(d->v, o)) + .3 * Len(G(d->w, o)) > .35) { d->duerme[z] = 0; d->lento[z] = 0; alguno = true; } } } } }
        if (!alguno) break; }   // alguien se ha despertado: se mira otra vez
      // 2. Preparar
      for (int i = 0; i < nc; i++) { fixed (Con* c = &C[i]) { Previo v; c->vn = Dot(Vel(d, c->a, c->ra) - Vel(d, c->b, c->rb), c->n);
        double k = Masa(d, I, c->a, c->ra, c->n) + Masa(d, I, c->b, c->rb, c->n); c->mn = k > 0 ? 1 / k : 0; k = Masa(d, I, c->a, c->ra, c->t1) + Masa(d, I, c->b, c->rb, c->t1); c->m1 = k > 0 ? 1 / k : 0; k = Masa(d, I, c->a, c->ra, c->t2) + Masa(d, I, c->b, c->rb, c->t2); c->m2 = k > 0 ? 1 / k : 0;
        if (antes.TryGetValue(c->id, out v)) { c->jn = v.jn; c->j1 = v.j1; c->j2 = v.j2; } } }
      // 3. Pasitos
      for (int s = 0; s < d->pasos; s++) {
        for (int b = 0; b < n; b++) if (d->im[b] > 0 && d->duerme[b] == 0) { d->v[3 * b + 1] -= d->grav * h; double k = 1 / (1 + .05 * h), kw = 1 / (1 + .35 * h); S(d->v, b, G(d->v, b) * k); S(d->w, b, G(d->w, b) * kw); }
        for (int i = 0; i < nc; i++) { V j = C[i].n * C[i].jn + C[i].t1 * C[i].j1 + C[i].t2 * C[i].j2; Da(d, I, C[i].a, C[i].ra, j, 1); Da(d, I, C[i].b, C[i].rb, j, -1); }
        Resuelve(d, I, C, nc, h, true, null);
        for (int b = 0; b < n; b++) if (d->duerme[b] == 0) { S(d->x, b, G(d->x, b) + G(d->v, b) * h); V w = G(d->w, b) * (h * .5); double* q = d->q + 4 * b; double x = q[0], y = q[1], z = q[2], e = q[3];
          q[0] += w.x * e + w.y * z - w.z * y; q[1] += w.y * e + w.z * x - w.x * z; q[2] += w.z * e + w.x * y - w.y * x; q[3] += -w.x * x - w.y * y - w.z * z;
          double l = 1 / Math.Sqrt(q[0] * q[0] + q[1] * q[1] + q[2] * q[2] + q[3] * q[3]); q[0] *= l; q[1] *= l; q[2] *= l; q[3] *= l; Matriz(q, d->R + 9 * b); }
        Resuelve(d, I, C, nc, h, false, null); }
      // 4. Rebote y golpes
      for (int i = 0; i < nc; i++) { fixed (Con* c = &C[i]) { if (c->maxj <= 0) continue; double g = -c->vn; if (g > d->golpe[c->a]) d->golpe[c->a] = g; if (c->b >= 0 && g > d->golpe[c->b]) d->golpe[c->b] = g; d->choco[c->a] = 1; if (c->b >= 0) d->choco[c->b] = 1;
        if (g < 1 || c->reb < .02) continue; double j = -c->mn * (Dot(Vel(d, c->a, c->ra) - Vel(d, c->b, c->rb), c->n) + c->reb * c->vn), nu = Math.Max(c->jn + j, 0); j = nu - c->jn; c->jn = nu; Da(d, I, c->a, c->ra, c->n, j); Da(d, I, c->b, c->rb, c->n, -j); } }
      antes.Clear(); for (int i = 0; i < nc; i++) if (C[i].jn > 0) antes[C[i].id] = new Previo { jn = C[i].jn, j1 = C[i].j1, j2 = C[i].j2 };
      // 5. A dormir los que llevan un rato quietos y tocan a otros igual de quietos
      var listo = new bool[n];
      for (int b = 0; b < n; b++) { double a = Len(G(d->v, b)), w = Len(G(d->w, b)); if (a > 45) S(d->v, b, G(d->v, b) * (45 / a)); if (w > 30) S(d->w, b, G(d->w, b) * (30 / w)); if (d->im[b] == 0 || d->duerme[b] != 0) continue; d->lento[b] = a < .10 && w < .16 ? d->lento[b] + dt : 0; listo[b] = d->lento[b] > .5 && d->choco[b] != 0; }
      for (int v = 0; v < 6; v++) for (int i = 0; i < nc; i++) { int a = C[i].a, b = C[i].b; if (b < 0 || C[i].maxj <= 0) continue; bool ma = d->im[a] > 0 && d->duerme[a] == 0, mb = d->im[b] > 0 && d->duerme[b] == 0; if (ma && mb && listo[a] != listo[b]) listo[a] = listo[b] = false; if (d->im[b] == 0 && Len(G(d->v, b)) > .02) listo[a] = false; if (d->im[a] == 0 && Len(G(d->v, a)) > .02) listo[b] = false; }
      for (int b = 0; b < n; b++) { if (listo[b]) { d->duerme[b] = 1; S(d->v, b, new V()); S(d->w, b, new V()); } if (d->x[3 * b + 1] < -60 && d->im[b] > 0) { d->im[b] = 0; S(d->v, b, new V()); S(d->w, b, new V()); } } }
    d->contactos = nc; return nc; }

  static void Mete(Datos* d, double* I, ref Con[] C, ref int nc, int a, int b, V p, V n, double s, long id) {
    if (nc == C.Length) Array.Resize(ref C, nc * 2);
    Con c = new Con(); c.a = a; c.b = b; c.n = n; c.id = id; c.suelo = b < 0; c.ra = p - G(d->x, a); c.la = MulT(d->R + 9 * a, c.ra); V q = p - n * s; if (b >= 0) { c.rb = q - G(d->x, b); c.lb = MulT(d->R + 9 * b, c.rb); } else c.lb = q; c.sep = 0;
    c.t1 = Math.Abs(n.x) > .7 ? Cross(n, new V(0, 1, 0)) : Cross(n, new V(1, 0, 0)); c.t1 = c.t1 * (1 / Len(c.t1)); c.t2 = Cross(n, c.t1);
    c.mu = Math.Sqrt(d->roce[a] * (b < 0 ? .7 : d->roce[b])) * 1.2; c.reb = Math.Max(d->rebote[a], b < 0 ? 0 : d->rebote[b]); C[nc++] = c; }
}
