"""OpenGL 3.3 directo por ctypes: sin PyOpenGL ni motores externos."""
import ctypes as C
import numpy as np

_dll = C.WinDLL("opengl32")
_dll.wglGetProcAddress.restype = C.c_void_p
_dll.wglGetProcAddress.argtypes = [C.c_char_p]

I, U, F, P, B = C.c_int, C.c_uint, C.c_float, C.c_void_p, C.c_ubyte
S = C.c_ssize_t
_SIGS = {
    "glViewport": (None, I, I, I, I), "glClearColor": (None, F, F, F, F), "glClear": (None, U),
    "glEnable": (None, U), "glDisable": (None, U), "glBlendFunc": (None, U, U), "glCullFace": (None, U),
    "glDepthMask": (None, B), "glColorMask": (None, B, B, B, B), "glDepthFunc": (None, U), "glGetError": (U,), "glGetString": (C.c_char_p, U),
    "glGetIntegerv": (None, U, P), "glFrontFace": (None, U), "glPolygonOffset": (None, F, F),
    "glGenTextures": (None, I, P), "glBindTexture": (None, U, U), "glTexParameteri": (None, U, U, I),
    "glTexParameterfv": (None, U, U, P),
    "glTexImage2D": (None, U, I, I, I, I, I, U, U, P), "glTexSubImage2D": (None, U, I, I, I, I, I, U, U, P),
    "glDeleteTextures": (None, I, P), "glPixelStorei": (None, U, I),
    "glReadPixels": (None, I, I, I, I, U, U, P), "glDrawArrays": (None, U, I, I),
    "glDrawElements": (None, U, I, U, P), "glActiveTexture": (None, U), "glGenerateMipmap": (None, U), "glDrawBuffer": (None, U),
    "glReadBuffer": (None, U),
    "glCreateShader": (U, U), "glShaderSource": (None, U, I, P, P), "glCompileShader": (None, U),
    "glGetShaderiv": (None, U, U, P), "glGetShaderInfoLog": (None, U, I, P, P), "glCreateProgram": (U,),
    "glAttachShader": (None, U, U), "glLinkProgram": (None, U), "glGetProgramiv": (None, U, U, P),
    "glGetProgramInfoLog": (None, U, I, P, P), "glUseProgram": (None, U), "glDeleteShader": (None, U),
    "glGetUniformLocation": (I, U, C.c_char_p), "glUniform1i": (None, I, I), "glUniform1f": (None, I, F),
    "glUniform2f": (None, I, F, F), "glUniform3f": (None, I, F, F, F), "glUniform4f": (None, I, F, F, F, F),
    "glUniform4fv": (None, I, I, P), "glUniform1fv": (None, I, I, P),
    "glUniformMatrix4fv": (None, I, I, B, P),
    "glGenVertexArrays": (None, I, P), "glBindVertexArray": (None, U), "glGenBuffers": (None, I, P),
    "glBindBuffer": (None, U, U), "glBufferData": (None, U, S, P, U), "glBufferSubData": (None, U, S, S, P),
    "glEnableVertexAttribArray": (None, U), "glVertexAttribPointer": (None, U, I, U, B, I, P),
    "glDeleteBuffers": (None, I, P), "glDeleteVertexArrays": (None, I, P),
    "glGenFramebuffers": (None, I, P), "glBindFramebuffer": (None, U, U),
    "glFramebufferTexture2D": (None, U, U, U, U, I), "glFramebufferRenderbuffer": (None, U, U, U, U),
    "glGenRenderbuffers": (None, I, P), "glBindRenderbuffer": (None, U, U),
    "glRenderbufferStorageMultisample": (None, U, I, U, I, I), "glCheckFramebufferStatus": (U, U),
    "glBlitFramebuffer": (None, I, I, I, I, I, I, I, I, U, U), "glDeleteFramebuffers": (None, I, P),
    "glDeleteRenderbuffers": (None, I, P),
}


def load():
    """Hay que llamarla con el contexto OpenGL ya creado."""
    for name, (res, *args) in _SIGS.items():
        addr = _dll.wglGetProcAddress(name.encode())
        if addr and addr not in (1, 2, 3) and addr != C.c_void_p(-1).value:
            globals()[name] = C.WINFUNCTYPE(res, *args)(addr)
        else:
            fn = getattr(_dll, name)
            fn.restype, fn.argtypes = res, args
            globals()[name] = fn


def ptr(a):
    return a.ctypes.data_as(P)


def gen(kind):
    v = U()
    globals()["glGen" + kind](1, C.byref(v))
    return v.value


def delete(kind, *ids):
    for i in ids:
        globals()["glDelete" + kind](1, C.byref(U(i)))


class Program:
    def __init__(self, vs, fs, name="?"):
        self.id = glCreateProgram()
        for kind, src in ((0x8B31, vs), (0x8B30, fs)):
            sh = glCreateShader(kind)
            raw = C.c_char_p(("#version 330 core\n" + src).encode())
            glShaderSource(sh, 1, C.byref(raw), None)
            glCompileShader(sh)
            ok = I()
            glGetShaderiv(sh, 0x8B81, C.byref(ok))
            if not ok.value:
                log = C.create_string_buffer(4096)
                glGetShaderInfoLog(sh, 4096, None, log)
                raise RuntimeError(f"Shader {name}: {log.value.decode(errors='replace')}")
            glAttachShader(self.id, sh)
            glDeleteShader(sh)
        glLinkProgram(self.id)
        ok = I()
        glGetProgramiv(self.id, 0x8B82, C.byref(ok))
        if not ok.value:
            log = C.create_string_buffer(4096)
            glGetProgramInfoLog(self.id, 4096, None, log)
            raise RuntimeError(f"Enlace {name}: {log.value.decode(errors='replace')}")
        self.loc = {}

    def use(self, **uniforms):
        glUseProgram(self.id)
        self.set(**uniforms)
        return self

    def set(self, **uniforms):
        for k, v in uniforms.items():
            loc = self.loc.get(k)
            if loc is None:
                loc = self.loc[k] = glGetUniformLocation(self.id, k.encode())
            if loc < 0:
                continue
            if isinstance(v, (bool, int, np.integer)):
                glUniform1i(loc, int(v))
            elif isinstance(v, (float, np.floating)):
                glUniform1f(loc, float(v))
            elif isinstance(v, np.ndarray) and v.shape == (4, 4):
                m = np.ascontiguousarray(v, np.float32)
                glUniformMatrix4fv(loc, 1, 1, ptr(m))
            elif isinstance(v, np.ndarray) and v.ndim == 2 and v.shape[1] == 4:
                m = np.ascontiguousarray(v, np.float32)
                glUniform4fv(loc, len(m), ptr(m))
            elif isinstance(v, np.ndarray) and v.ndim == 1 and len(v) > 4:
                m = np.ascontiguousarray(v, np.float32)
                glUniform1fv(loc, len(m), ptr(m))
            else:
                [None, None, glUniform2f, glUniform3f, glUniform4f][len(v)](loc, *map(float, v))


class Mesh:
    """Vértices entrelazados en float32 más índices opcionales."""

    def __init__(self, data, layout, index=None, dynamic=False):
        data = np.ascontiguousarray(data, np.float32)
        self.vao, self.vbo, self.ibo = gen("VertexArrays"), gen("Buffers"), 0
        self.count = len(data)
        glBindVertexArray(self.vao)
        glBindBuffer(0x8892, self.vbo)
        glBufferData(0x8892, data.nbytes, ptr(data), 0x88E8 if dynamic else 0x88E4)
        off = 0
        for i, n in enumerate(layout):
            glEnableVertexAttribArray(i)
            glVertexAttribPointer(i, n, 0x1406, 0, sum(layout) * 4, off * 4)
            off += n
        if index is not None:
            index = np.ascontiguousarray(index, np.uint32).ravel()
            self.ibo, self.count = gen("Buffers"), len(index)
            glBindBuffer(0x8893, self.ibo)
            glBufferData(0x8893, index.nbytes, ptr(index), 0x88E4)
        glBindVertexArray(0)

    def update(self, data):
        data = np.ascontiguousarray(data, np.float32)
        glBindBuffer(0x8892, self.vbo)
        glBufferSubData(0x8892, 0, data.nbytes, ptr(data))

    def draw(self, mode=4, count=None):
        glBindVertexArray(self.vao)
        if self.ibo:
            glDrawElements(mode, self.count, 0x1405, None)
        else:
            glDrawArrays(mode, 0, self.count if count is None else count)

    def free(self):
        delete("VertexArrays", self.vao)
        delete("Buffers", *([self.vbo, self.ibo] if self.ibo else [self.vbo]))


class Texture:
    def __init__(self, w, h, internal=0x8058, fmt=0x1908, kind=0x1401, linear=True):
        self.id, self.w, self.h, self.fmt, self.kind = gen("Textures"), w, h, fmt, kind
        glBindTexture(0x0DE1, self.id)
        glTexImage2D(0x0DE1, 0, internal, w, h, 0, fmt, kind, None)
        for k, v in ((0x2801, 0x2601 if linear else 0x2600), (0x2800, 0x2601 if linear else 0x2600),
                     (0x2802, 0x812F), (0x2803, 0x812F)):
            glTexParameteri(0x0DE1, k, v)

    def upload(self, raw):
        glBindTexture(0x0DE1, self.id)
        glPixelStorei(0x0CF5, 1)
        if isinstance(raw, np.ndarray):
            raw = np.ascontiguousarray(raw)
            glTexSubImage2D(0x0DE1, 0, 0, 0, self.w, self.h, self.fmt, self.kind, ptr(raw))
        else:
            buf = (C.c_ubyte * len(raw)).from_buffer_copy(raw)
            glTexSubImage2D(0x0DE1, 0, 0, 0, self.w, self.h, self.fmt, self.kind, C.cast(buf, P))

    def mipmap(self):
        """Versiones reducidas, para que las líneas finas no parpadeen de lejos."""
        glBindTexture(0x0DE1, self.id)
        glGenerateMipmap(0x0DE1)
        glTexParameteri(0x0DE1, 0x2801, 0x2703)
        glTexParameteri(0x0DE1, 0x813D, 5)
        return self

    def bind(self, unit=0):
        glActiveTexture(0x84C0 + unit)
        glBindTexture(0x0DE1, self.id)


class Target:
    """Framebuffer con color HDR; con muestras > 0 usa MSAA."""

    def __init__(self, w, h, samples=0, internal=0x881A):
        self.w, self.h, self.fbo, self.rbos, self.tex = w, h, gen("Framebuffers"), [], None
        glBindFramebuffer(0x8D40, self.fbo)
        if samples:
            for fmt, at in ((internal, 0x8CE0), (0x81A6, 0x8D00)):
                rb = gen("Renderbuffers")
                glBindRenderbuffer(0x8D41, rb)
                glRenderbufferStorageMultisample(0x8D41, samples, fmt, w, h)
                glFramebufferRenderbuffer(0x8D40, at, 0x8D41, rb)
                self.rbos.append(rb)
        else:
            half = internal == 0x881A
            self.tex = Texture(w, h, internal, 0x1908, 0x140B if half else 0x1401)
            glFramebufferTexture2D(0x8D40, 0x8CE0, 0x0DE1, self.tex.id, 0)
        if glCheckFramebufferStatus(0x8D40) != 0x8CD5:
            raise RuntimeError("La tarjeta gráfica no aceptó el framebuffer")

    def bind(self):
        glBindFramebuffer(0x8D40, self.fbo)
        glViewport(0, 0, self.w, self.h)

    def resolve(self, other):
        glBindFramebuffer(0x8CA8, self.fbo)
        glBindFramebuffer(0x8CA9, other.fbo)
        glBlitFramebuffer(0, 0, self.w, self.h, 0, 0, other.w, other.h, 0x4000, 0x2600)

    def free(self):
        delete("Framebuffers", self.fbo)
        delete("Renderbuffers", *self.rbos)
        if self.tex:
            delete("Textures", self.tex.id)
