/* A small Objective-C runtime (x86-64) with stand-ins for the parts of Foundation, UIKit and WebKit that Kioku's
 * platform layer uses, for t97_f.py: Kioku's own webview.py and rubicon's own code run on Linux with the type
 * signatures Apple's classes have, and every message they send is counted (and named). */
#define _GNU_SOURCE
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct cls *Class;
typedef const char *SEL;
typedef void *IMP;
typedef struct obj { Class isa; long rc; void *p[8]; } *id;
typedef struct meth { SEL name; const char *types; IMP imp; } *Method;
typedef struct ivar { const char *name, *types; long offset; struct ivar *next; } *Ivar;
struct cls { Class isa; long rc; Class super; const char *name; int meta; long size; Method *m; unsigned nm, cap; Ivar iv; };
typedef struct { double x, y, w, h; } CGRect;
typedef struct { uintptr_t location, length; } NSRange;

long fo_msgs, fo_runtime, fo_live;            /* messages sent, other runtime calls, objects alive */
static char *logbuf; static size_t logcap, loglen; static int logging_on;
static void logline(const char *a, const char *b) {
  if (!logging_on) return;
  size_t n = strlen(a) + strlen(b) + 3;
  if (loglen + n + 1 > logcap) { logcap = (logcap + n) * 2 + 4096; logbuf = realloc(logbuf, logcap); }
  loglen += sprintf(logbuf + loglen, "%s %s\n", a, b);
}
void fo_log(int on) { logging_on = on; loglen = 0; if (logbuf) logbuf[0] = 0; }
const char *fo_log_text(void) { return logbuf ? logbuf : ""; }
#define RT(n) (fo_runtime++, logline("rt", n))

/* selectors */
static pthread_mutex_t mu = PTHREAD_MUTEX_INITIALIZER;
static char *sels[65536];
SEL sel_registerName(const char *s) {
  unsigned h = 5381; for (const char *c = s; *c; c++) h = h * 33 + (unsigned char)*c;
  pthread_mutex_lock(&mu);
  h &= 65535; while (sels[h] && strcmp(sels[h], s)) h = (h + 1) & 65535;
  if (!sels[h]) sels[h] = strdup(s);
  char *r = sels[h];
  pthread_mutex_unlock(&mu); return r;
}
const char *sel_getName(SEL s) { return s; }
int sel_isEqual(SEL a, SEL b) { return a == b; }

/* classes */
static Class classes[4096]; static unsigned nclasses;
static Class root_meta, NSObjectC, ProtocolC;
static Method find_method(Class c, SEL s) {
  for (; c; c = c->super) for (unsigned i = 0; i < c->nm; i++) if (c->m[i]->name == s) return c->m[i];
  return NULL;
}
static void put_method(Class c, SEL s, IMP imp, const char *types) {
  for (unsigned i = 0; i < c->nm; i++) if (c->m[i]->name == s) { c->m[i]->imp = imp; return; }
  if (c->nm == c->cap) { c->cap = c->cap * 2 + 8; c->m = realloc(c->m, c->cap * sizeof(Method)); }
  Method m = malloc(sizeof *m); m->name = s; m->types = strdup(types); m->imp = imp; c->m[c->nm++] = m;
}
static Class make(Class super, const char *name) {
  Class c = calloc(1, sizeof *c), m = calloc(1, sizeof *m);
  c->name = m->name = strdup(name); c->rc = m->rc = 1 << 20; m->meta = 1; c->super = super; c->isa = m;
  c->size = super ? super->size : (long)sizeof(struct obj);
  if (super) { m->super = super->isa; m->isa = root_meta; }
  else { root_meta = m; m->isa = m; m->super = c; }
  return c;
}
static Class known(const char *n) { for (unsigned i = 0; i < nclasses; i++) if (!strcmp(classes[i]->name, n)) return classes[i]; return NULL; }
static Class reg(Class c) { classes[nclasses++] = c; return c; }
Class objc_getClass(const char *n) {
  Class c = known(n);
  static const char *pre[] = {"NS", "UI", "WK", "CA", "AV", "GC", "CL", "MP", "UT", 0};
  if (!c) for (int i = 0; pre[i]; i++) if (!strncmp(n, pre[i], 2)) return reg(make(NSObjectC, n));
  return c;
}
Class objc_getMetaClass(const char *n) { Class c = objc_getClass(n); return c ? c->isa : NULL; }
Class object_getClass(id o) { RT("object_getClass"); return o ? o->isa : NULL; }
int object_isClass(id o) { RT("object_isClass"); return o && o->isa && o->isa->meta; }
const char *object_getClassName(id o) { return o ? o->isa->name : "nil"; }
Class class_getSuperclass(Class c) { RT("class_getSuperclass"); return c ? c->super : NULL; }
const char *class_getName(Class c) { return c ? c->name : "nil"; }
int class_isMetaClass(Class c) { return c && c->meta; }
Method *class_copyMethodList(Class c, unsigned *n) {
  RT("class_copyMethodList"); Method *r = malloc((c->nm + 1) * sizeof(Method));
  memcpy(r, c->m, c->nm * sizeof(Method)); r[c->nm] = 0; if (n) *n = c->nm; return r;
}
SEL method_getName(Method m) { return m->name; }
const char *method_getTypeEncoding(Method m) { return m->types; }
IMP method_getImplementation(Method m) { return m->imp; }
IMP method_setImplementation(Method m, IMP i) { IMP o = m->imp; m->imp = i; return o; }
Method class_getInstanceMethod(Class c, SEL s) { return find_method(c, s); }
Method class_getClassMethod(Class c, SEL s) { return find_method(c->isa, s); }
IMP class_getMethodImplementation(Class c, SEL s) { Method m = find_method(c, s); return m ? m->imp : NULL; }
int class_respondsToSelector(Class c, SEL s) { return find_method(c, s) != NULL; }
int class_addMethod(Class c, SEL s, IMP imp, const char *t) {
  for (unsigned i = 0; i < c->nm; i++) if (c->m[i]->name == s) return 0;
  put_method(c, s, imp, t); return 1;
}
IMP class_replaceMethod(Class c, SEL s, IMP imp, const char *t) {
  for (unsigned i = 0; i < c->nm; i++) if (c->m[i]->name == s) { IMP o = c->m[i]->imp; c->m[i]->imp = imp; return o; }
  put_method(c, s, imp, t); return NULL;
}
Class objc_allocateClassPair(Class super, const char *name, size_t extra) { return known(name) ? NULL : make(super, name); }
void objc_registerClassPair(Class c) { reg(c); }
int class_addIvar(Class c, const char *name, size_t size, uint8_t align, const char *types) {
  Ivar v = calloc(1, sizeof *v); v->name = strdup(name); v->types = strdup(types);
  c->size = (c->size + 15) & ~15L; v->offset = c->size; c->size += size; v->next = c->iv; c->iv = v; return 1;
}
Ivar class_getInstanceVariable(Class c, const char *n) {
  for (; c; c = c->super) for (Ivar v = c->iv; v; v = v->next) if (!strcmp(v->name, n)) return v;
  return NULL;
}
long ivar_getOffset(Ivar v) { return v->offset; }
const char *ivar_getName(Ivar v) { return v->name; }
const char *ivar_getTypeEncoding(Ivar v) { return v->types; }
void *object_getIvar(id o, Ivar v) { return *(void **)((char *)o + v->offset); }
void object_setIvar(id o, Ivar v, void *x) { *(void **)((char *)o + v->offset) = x; }
int class_addProtocol(Class c, id p) { return 1; }
int class_addProperty(Class c, const char *n, void *a, unsigned k) { return 1; }

/* properties Apple's headers declare */
static const char *props[] = {
  "NSObject.description", "NSObject.debugDescription", "NSString.UTF8String", "NSString.length",
  "NSValue.objCType", "NSNumber.boolValue", "NSNumber.longLongValue", "NSNumber.unsignedLongLongValue", "NSNumber.doubleValue",
  "NSArray.count", "NSURL.absoluteString", "NSURLRequest.URL", "NSError.code", "NSError.localizedDescription",
  "WKWebView.configuration", "WKWebView.navigationDelegate", "WKWebView.UIDelegate", "WKWebView.backForwardList",
  "WKWebView.title", "WKWebView.URL", "WKWebView.scrollView", "WKWebView.allowsLinkPreview", "WKWebView.inspectable",
  "WKWebView.underPageBackgroundColor", "WKWebView.themeColor",
  "UIView.superview", "UIView.subviews", "UIView.window", "UIView.frame", "UIView.bounds", "UIView.backgroundColor",
  "UIView.hidden", "UIView.opaque", "UIView.userInteractionEnabled", "UIView.autoresizingMask",
  "UIScrollView.bouncesZoom", "UIScrollView.contentInsetAdjustmentBehavior",
  "WKWebViewConfiguration.userContentController", "WKWebViewConfiguration.preferences",
  "WKWebViewConfiguration.allowsInlineMediaPlayback", "WKWebViewConfiguration.mediaTypesRequiringUserActionForPlayback",
  "+WKContentWorld.pageWorld", "WKUserContentController.userScripts",
  "WKScriptMessage.body", "WKScriptMessage.webView", "WKScriptMessage.frameInfo", "WKScriptMessage.name", "WKScriptMessage.world",
  "WKFrameInfo.mainFrame", "WKFrameInfo.request", "WKNavigationAction.targetFrame", "WKNavigationAction.sourceFrame",
  "WKNavigationAction.navigationType", "WKNavigationAction.request", "WKBackForwardList.backItem", "WKBackForwardList.forwardItem",
  "WKBackForwardList.currentItem", "WKBackForwardListItem.URL", 0};
void *class_getProperty(Class c, const char *n) {
  RT("class_getProperty"); char k[256];
  for (; c; c = c->super) {
    snprintf(k, sizeof k, "%s%s.%s", c->meta ? "+" : "", c->name, n);
    for (int i = 0; props[i]; i++) if (!strcmp(props[i], k)) return (void *)props[i];
  }
  return NULL;
}
void **class_copyPropertyList(Class c, unsigned *n) { if (n) *n = 0; return NULL; }

/* protocols, associated objects: as much as rubicon's import needs */
static id protos[256]; static unsigned nprotos;
id objc_getProtocol(const char *n) {
  for (unsigned i = 0; i < nprotos; i++) if (!strcmp(protos[i]->p[0], n)) return protos[i];
  id p = calloc(1, sizeof *p); p->isa = ProtocolC; p->rc = 1 << 20; p->p[0] = strdup(n); return protos[nprotos++] = p;
}
const char *protocol_getName(id p) { return p->p[0]; }
struct assoc { id o; const void *k; id v; struct assoc *next; }; static struct assoc *assocs;
id objc_getAssociatedObject(id o, const void *k) { for (struct assoc *a = assocs; a; a = a->next) if (a->o == o && a->k == k) return a->v; return NULL; }
id objc_retain_(id o); void objc_release_(id o);
void objc_setAssociatedObject(id o, const void *k, id v, uintptr_t policy) {
  for (struct assoc *a = assocs; a; a = a->next) if (a->o == o && a->k == k) { id old = a->v; a->v = v; objc_retain_(v); objc_release_(old); return; }
  struct assoc *a = malloc(sizeof *a); a->o = o; a->k = k; a->v = v; a->next = assocs; assocs = a; objc_retain_(v);
}
#define STUB(n) void *n(void) { return NULL; }
STUB(class_conformsToProtocol) STUB(class_copyIvarList) STUB(class_copyProtocolList) STUB(class_getClassVariable)
STUB(class_getInstanceSize) STUB(class_getIvarLayout) STUB(class_getVersion) STUB(class_getWeakIvarLayout) STUB(class_setIvarLayout)
STUB(class_setVersion) STUB(class_setWeakIvarLayout) STUB(method_exchangeImplementations) STUB(objc_allocateProtocol)
STUB(objc_copyProtocolList) STUB(objc_registerProtocol) STUB(objc_removeAssociatedObjects) STUB(objc_loadWeakRetained)
STUB(objc_storeWeak) STUB(property_copyAttributeList) STUB(property_getAttributes) STUB(property_getName)
STUB(protocol_addMethodDescription) STUB(protocol_addProperty) STUB(protocol_addProtocol) STUB(protocol_conformsToProtocol)
STUB(protocol_copyMethodDescriptionList) STUB(protocol_copyPropertyList) STUB(protocol_copyProtocolList)
STUB(protocol_getMethodDescription) STUB(objc_autoreleaseReturnValue)

/* memory */
static id *pool; static unsigned npool, cappool;
id objc_retain_(id o) { if (o) o->rc++; return o; }
static SEL s_dealloc;
void objc_release_(id o) {
  if (!o) return;
  if (--o->rc == 0) { Method m = find_method(o->isa, s_dealloc); ((void (*)(id, SEL))m->imp)(o, s_dealloc); }
}
static id pooled(id o) { if (o) { if (npool == cappool) { cappool = cappool * 2 + 256; pool = realloc(pool, cappool * sizeof(id)); } pool[npool++] = o; } return o; }
void fo_drain(void) { while (npool) objc_release_(pool[--npool]); }   /* what the run loop does after each turn */
void *objc_autoreleasePoolPush(void) { return (void *)(uintptr_t)(npool + 1); }
void objc_autoreleasePoolPop(void *p) { unsigned n = (uintptr_t)p - 1; while (npool > n) objc_release_(pool[--npool]); }
static id new(Class c) { id o = calloc(1, c->size); o->isa = c; o->rc = 1; fo_live++; return o; }

/* sending */
__attribute__((used)) IMP fo_lookup(id self, SEL op) {
  __atomic_add_fetch(&fo_msgs, 1, __ATOMIC_RELAXED);
  Class c = self->isa; Method m = find_method(c, op);
  if (logging_on) { char b[256]; snprintf(b, sizeof b, "%s%s", c->meta ? "+" : "-", c->meta ? ((Class)self)->name : c->name); logline(b, op); }
  if (!m) { fprintf(stderr, "fakeobjc: %s%s doesn't know %s\n", c->meta ? "+" : "-", c->name, op); abort(); }
  return m->imp;
}
__attribute__((used)) IMP fo_lookup_super(void **sup, SEL op) {
  __atomic_add_fetch(&fo_msgs, 1, __ATOMIC_RELAXED);
  Method m = find_method((Class)sup[1], op); logline("super", op);
  if (!m) { fprintf(stderr, "fakeobjc: super doesn't know %s\n", op); abort(); }
  return m->imp;
}
#define SAVE "pushq %rbp\n movq %rsp,%rbp\n subq $208,%rsp\n movq %rdi,(%rsp)\n movq %rsi,8(%rsp)\n movq %rdx,16(%rsp)\n movq %rcx,24(%rsp)\n movq %r8,32(%rsp)\n movq %r9,40(%rsp)\n movq %rax,48(%rsp)\n movaps %xmm0,64(%rsp)\n movaps %xmm1,80(%rsp)\n movaps %xmm2,96(%rsp)\n movaps %xmm3,112(%rsp)\n movaps %xmm4,128(%rsp)\n movaps %xmm5,144(%rsp)\n movaps %xmm6,160(%rsp)\n movaps %xmm7,176(%rsp)\n"
#define REST "movq %rax,%r11\n movq (%rsp),%rdi\n movq 8(%rsp),%rsi\n movq 16(%rsp),%rdx\n movq 24(%rsp),%rcx\n movq 32(%rsp),%r8\n movq 40(%rsp),%r9\n movq 48(%rsp),%rax\n movaps 64(%rsp),%xmm0\n movaps 80(%rsp),%xmm1\n movaps 96(%rsp),%xmm2\n movaps 112(%rsp),%xmm3\n movaps 128(%rsp),%xmm4\n movaps 144(%rsp),%xmm5\n movaps 160(%rsp),%xmm6\n movaps 176(%rsp),%xmm7\n leave\n"
__asm__(".text\n.globl objc_msgSend\n.type objc_msgSend,@function\nobjc_msgSend:\n testq %rdi,%rdi\n jz 1f\n" SAVE "call fo_lookup@PLT\n" REST "jmp *%r11\n1: xorl %eax,%eax\n xorl %edx,%edx\n pxor %xmm0,%xmm0\n pxor %xmm1,%xmm1\n ret\n"
        ".globl objc_msgSend_fpret\n.type objc_msgSend_fpret,@function\nobjc_msgSend_fpret: jmp objc_msgSend@PLT\n"
        ".globl objc_msgSend_stret\n.type objc_msgSend_stret,@function\nobjc_msgSend_stret:\n" SAVE "movq %rsi,%rdi\n movq %rdx,%rsi\n call fo_lookup@PLT\n" REST "jmp *%r11\n"
        ".globl objc_msgSendSuper\n.type objc_msgSendSuper,@function\nobjc_msgSendSuper:\n" SAVE "call fo_lookup_super@PLT\n" REST "movq (%rdi),%rdi\n jmp *%r11\n"
        ".globl objc_msgSendSuper_stret\n.type objc_msgSendSuper_stret,@function\nobjc_msgSendSuper_stret: ud2\n");
void *_NSConcreteStackBlock[32]; void *_NSConcreteGlobalBlock[32];

/* blocks */
struct blk { void *isa; int flags, reserved; void *invoke; struct { unsigned long reserved, size; void (*copy)(void *, void *); void (*dispose)(void *); } *desc; };
static struct blk *block_copy(struct blk *b) {
  if (!b) return NULL;
  struct blk *c = malloc(b->desc->size); memcpy(c, b, b->desc->size);
  if (b->flags & (1 << 25)) b->desc->copy(c, b);
  return c;
}
static void block_free(struct blk *b) { if (b) { if (b->flags & (1 << 25)) b->desc->dispose(b); free(b); } }

/* NSObject */
static id o_alloc(Class c, SEL s) { return new(c); }
static id o_self(id o, SEL s) { return o; }
static id o_new(Class c, SEL s) { return new(c); }
static id o_retain(id o, SEL s) { return objc_retain_(o); }
static void o_release(id o, SEL s) { objc_release_(o); }
static id o_autorelease(id o, SEL s) { return pooled(o); }
static void o_dealloc(id o, SEL s) { fo_live--; free(o); }
static int o_kind(id o, SEL s, Class k) { for (Class c = o->isa; c; c = c->super) if (c == k) return 1; return 0; }
static int o_responds(id o, SEL s, SEL q) { return find_method(o->isa, q) != NULL; }
static long o_hash(id o, SEL s) { return (long)o >> 4; }
static void o_nop(id o, SEL s) {}
static void o_set(id o, SEL s, void *v) {}
static void o_set2(id o, SEL s, void *v, void *w) {}

/* NSString, NSNumber, NSArray, NSURL */
static Class StringC, NumberC, ArrayC, MutArrayC, DictC, MutDictC, NullC, URLC, RequestC;
long fo_strings, fo_string_bytes;
id fo_string(const char *s) { id o = new(StringC); o->p[0] = strdup(s ? s : ""); fo_strings++; fo_string_bytes += strlen(o->p[0]); return pooled(o); }
static const char *text(id o) { return o ? o->p[0] : ""; }
static id str_make(Class c, SEL s, const char *t) { return fo_string(t); }
static id str_copy(Class c, SEL s, id t) { return fo_string(text(t)); }
static const char *str_utf8(id o, SEL s) { return o->p[0]; }
static unsigned long str_len(id o, SEL s) { return strlen(o->p[0]); }
static int str_eq(id o, SEL s, id b) { return b && !strcmp(text(o), text(b)); }
static id str_desc(id o, SEL s) { return o; }
static void str_dealloc(id o, SEL s) { free(o->p[0]); o_dealloc(o, s); }
static id obj_desc(id o, SEL s) { return fo_string(o->isa->name); }
static id num(char kind, long long i, double d) { id o = new(NumberC); o->p[0] = (void *)(long)kind; memcpy(&o->p[1], &i, 8); memcpy(&o->p[2], &d, 8); return pooled(o); }
static id num_bool(Class c, SEL s, int v) { return num('B', v & 1, v & 1); }
static id num_long(Class c, SEL s, long v) { return num('q', v, v); }
static id num_double(Class c, SEL s, double v) { return num('d', (long long)v, v); }
id fo_number(double v) { return num('d', (long long)v, v); }
id fo_bool(int v) { return num('B', v, v); }
static const char *num_type(id o, SEL s) { static char t[256][2]; int k = (int)(long)o->p[0]; t[k][0] = k; return t[k]; }
static int num_b(id o, SEL s) { return o->p[1] != 0; }
static long long num_ll(id o, SEL s) { long long i; memcpy(&i, &o->p[1], 8); return i; }
static double num_d(id o, SEL s) { double d; memcpy(&d, &o->p[2], 8); return d; }
static id arr_new(Class c, SEL s, long n) { return pooled(new(MutArrayC)); }
static void arr_add(id o, SEL s, id v) { long n = (long)o->p[1]; o->p[0] = realloc(o->p[0], (n + 1) * sizeof(id)); ((id *)o->p[0])[n] = objc_retain_(v); o->p[1] = (void *)(n + 1); }
static unsigned long arr_count(id o, SEL s) { return (unsigned long)o->p[1]; }
static id arr_at(id o, SEL s, unsigned long i) { return ((id *)o->p[0])[i]; }
static void arr_dealloc(id o, SEL s) { for (long i = 0; i < (long)o->p[1]; i++) objc_release_(((id *)o->p[0])[i]); free(o->p[0]); o_dealloc(o, s); }
static id arr_one(Class c, SEL s, id v) { id o = pooled(new(MutArrayC)); arr_add(o, 0, v); return o; }
static id null_null(Class c, SEL s) { static id n; if (!n) { n = new(NullC); n->rc = 1 << 20; } return n; }
id fo_null(void) { return null_null(NullC, 0); }
id fo_url(const char *u) { id o = new(URLC); o->p[0] = strdup(u); return pooled(o); }
static id url_make(Class c, SEL s, id t) { return fo_url(text(t)); }
static id url_path(Class c, SEL s, id t) { char u[2048]; snprintf(u, sizeof u, "file://%s", text(t)); return fo_url(u); }
static id url_file(Class c, SEL s, id t, int d) { return fo_url(text(t)); }
static int url_isfile(id o, SEL s) { return !strncmp(text(o), "file:", 5); }
static id url_abs(id o, SEL s) { return fo_string(text(o)); }
static id req_make(Class c, SEL s, id url) { id o = new(RequestC); o->p[0] = strdup(text(url)); return pooled(o); }
static id req_url(id o, SEL s) { return fo_url(text(o)); }
static void req_header(id o, SEL s, id value, id key) {
  const char *was = o->p[1] ? o->p[1] : ""; char *now;
  if (asprintf(&now, "%s%s: %s\n", was, text(key), text(value)) > 0) { free(o->p[1]); o->p[1] = now; }
}
static void req_dealloc(id o, SEL s) { free(o->p[1]); str_dealloc(o, s); }

/* UIKit and WebKit */
static Class ViewC, ScrollC, WebC, ConfigC, ControllerC, ScriptC, MessageC, FrameC, ActionC, WorldC, ColorC, ListC;
long fo_scripts_added, fo_scripts_removed, fo_script_bytes, fo_loads, fo_evals, fo_eval_bytes, fo_replies;
static char *last_eval, *last_load, *last_reply, *last_headers;
const char *fo_last_eval(void) { return last_eval ? last_eval : ""; }
const char *fo_last_load(void) { return last_load ? last_load : ""; }
const char *fo_last_headers(void) { return last_headers ? last_headers : ""; }   /* its request's, a line each */
const char *fo_last_reply(void) { return last_reply ? last_reply : ""; }
static void keep(char **slot, const char *s) { char *n = strdup(s ? s : ""); free(*slot); *slot = n; }
id fo_view(void) { return new(ViewC); }
static CGRect v_rect(id o, SEL s) { CGRect r = {0, 0, 393, 700}; return r; }
static CGRect last_rect; CGRect fo_last_rect(void) { return last_rect; }
static void v_setrect(id o, SEL s, CGRect r) { last_rect = r; }
static id v_init(id o, SEL s, CGRect r) { return o; }
static id v_super(id o, SEL s) { return o->p[4]; }
static void v_add(id o, SEL s, id v) { v->p[4] = o; }
static void v_insert(id o, SEL s, id v, long i) { v->p[4] = i == 0 ? o : NULL; }
static void v_removed(id o, SEL s) { o->p[4] = NULL; }
static id v_subviews(id o, SEL s) { return pooled(new(MutArrayC)); }
static id v_window(id o, SEL s) { return o->p[4]; }
typedef struct { double x, y; } CGPoint2;
static CGPoint2 v_convert(id o, SEL s, CGPoint2 p, id to) { if (!to) for (id at = o; at->p[4]; at = at->p[4]) p.y += 59; return p; }   /* each view starts 59 down in its parent */
static int v_clips(id o, SEL s) { return o->p[5] != NULL; }
static void v_setclips(id o, SEL s, int on) { o->p[5] = (void *)(long)(on & 1); }
static void v_setalpha(id o, SEL s, double a) { memcpy(&o->p[6], &a, 8); }
static double v_alpha(id o, SEL s) { double a; memcpy(&a, &o->p[6], 8); return a; }
static id conf_controller(id o, SEL s) { if (!o->p[0]) o->p[0] = new(ControllerC); return o->p[0]; }
static id conf_prefs(id o, SEL s) { static id p; if (!p) p = new(NSObjectC); return p; }
long fo_code = -1004;   /* of the errors told from now on: NSURLErrorCannotConnectToHost; -999 cancelled, 102 interrupted */
static id err_text(id o, SEL s) { return fo_string("The network connection was lost."); }
static long err_code(id o, SEL s) { return fo_code; }
static id world(Class c, SEL s) { static id w; if (!w) w = new(WorldC); return w; }
static id web_init(id o, SEL s, CGRect r, id conf) { o->p[0] = objc_retain_(conf_controller(conf, 0)); ((id)o->p[0])->p[7] = o; return o; }
static id web_scroll(id o, SEL s) { if (!o->p[3]) o->p[3] = new(ScrollC); return o->p[3]; }
static id web_url(id o, SEL s) { return o->p[1] ? fo_url(o->p[1]) : NULL; }
static id web_title(id o, SEL s) { return fo_string("title"); }
static id web_load(id o, SEL s, id r) { fo_loads++; keep(&last_load, text(r)); keep(&last_headers, r->p[1]); keep((char **)&o->p[1], text(r)); return NULL; }
static id web_loadhtml(id o, SEL s, id html, id base) { fo_loads++; keep(&last_load, text(html)); keep((char **)&o->p[1], text(base)); return NULL; }
static id web_reload(id o, SEL s) { fo_loads++; return NULL; }
struct pend { struct blk *b; struct pend *next; }; static struct pend *first, **last = &first;
static void web_eval(id o, SEL s, id js, struct blk *b) {
  fo_evals++; fo_eval_bytes += strlen(text(js)); keep(&last_eval, text(js));
  if (!b) return;
  struct pend *p = malloc(sizeof *p); p->b = block_copy(b); p->next = NULL; *last = p; last = &p->next;
}
/* the web process answers the oldest script that wanted an answer; 0: none waits */
int fo_answer(id result, id error) {
  struct pend *p = first; if (!p) return 0;
  first = p->next; if (!first) last = &first;
  ((void (*)(void *, id, id))p->b->invoke)(p->b, result, error); block_free(p->b); free(p); return 1;
}
int fo_forget(void) { struct pend *p = first; if (!p) return 0; first = p->next; if (!first) last = &first; block_free(p->b); free(p); return 1; } /* a page that never answers */
static id scr_init(id o, SEL s, id src, long when, int main) { o->p[0] = strdup(text(src)); o->p[1] = (void *)when; o->p[2] = (void *)(long)main; return o; }
static void scr_dealloc(id o, SEL s) { free(o->p[0]); o_dealloc(o, s); }
static void con_add(id o, SEL s, id script) { fo_scripts_added++; fo_script_bytes += strlen(text(script)); if (!o->p[0]) o->p[0] = new(MutArrayC); arr_add(o->p[0], s, script); }
static void con_clear(id o, SEL s) { fo_scripts_removed++; if (o->p[0]) { objc_release_(o->p[0]); o->p[0] = NULL; } }
static id con_scripts(id o, SEL s) { if (!o->p[0]) o->p[0] = new(MutArrayC); return o->p[0]; }
static void con_handler(id o, SEL s, id h, id name) { o->p[1] = h; }
static void con_handler3(id o, SEL s, id h, id w, id name) { o->p[2] = h; }
static void con_nohandlers(id o, SEL s) { o->p[1] = o->p[2] = NULL; }
long fo_script_count(id con) { return con->p[0] ? (long)((id)con->p[0])->p[1] : 0; }
const char *fo_script_source(id con, long i) { return text(((id *)((id)con->p[0])->p[0])[i]); }
static id msg_body(id o, SEL s) { return o->p[0]; }
static id msg_name(id o, SEL s) { return o->p[1]; }
static id msg_frame(id o, SEL s) { return o->p[2]; }
static id msg_web(id o, SEL s) { return o->p[3]; }
static int frame_main(id o, SEL s) { return (int)(long)o->p[0]; }
static id act_request(id o, SEL s) { return o->p[0]; }
static id act_frame(id o, SEL s) { return o->p[1]; }
static long act_type(id o, SEL s) { return (long)o->p[2]; }
static double last_color[4]; double fo_last_color(int i) { return last_color[i]; }
static id color(Class c, SEL s, double r, double g, double b, double a) { last_color[0] = r; last_color[1] = g; last_color[2] = b; last_color[3] = a; return pooled(new(ColorC)); }
static id list_item(id o, SEL s) { return NULL; }
static id web_list(id o, SEL s) { static id l; if (!l) l = new(ListC); return l; }
static id frame(int main) { id f = new(FrameC); f->p[0] = (void *)(long)main; return pooled(f); }
static struct { unsigned long reserved, size; } plain = {0, sizeof(struct blk)};
static void replied(void *b, id result, id error) { fo_replies++; char *t; if (asprintf(&t, "%s%s", error ? "error " : "", text(error ? error : result)) >= 0) { keep(&last_reply, t); free(t); } }
static long decided;
static void deciding(void *b, long policy) { decided = policy; }
/* a page's message: the handler with a reply for "kiokuChannel", else the other one. 0: no handler (closed) */
int fo_post(id web, const char *name, const char *body, int main) {
  id con = web->p[0], m; int channel = !strcmp(name, "kiokuChannel"); id h = con->p[channel ? 2 : 1];
  if (!h) return 0;
  m = new(MessageC); m->p[0] = objc_retain_(fo_string(body)); m->p[1] = objc_retain_(fo_string(name)); m->p[2] = objc_retain_(frame(main)); m->p[3] = web;
  pooled(m);
  if (channel) {
    struct blk b = {_NSConcreteGlobalBlock, 0, 0, replied, (void *)&plain};
    SEL s = sel_registerName("userContentController:didReceiveScriptMessage:replyHandler:");
    ((void (*)(id, SEL, id, id, void *))find_method(h->isa, s)->imp)(h, s, con, m, &b);
  } else {
    SEL s = sel_registerName("userContentController:didReceiveScriptMessage:");
    ((void (*)(id, SEL, id, id))find_method(h->isa, s)->imp)(h, s, con, m);
  }
  return 1;
}
/* a page load as WebKit reports it: step 0 the decision (1: allowed), 1 started, 2 finished, 3 failed, 4 the process ended */
long fo_navigate(id web, id delegate, int step, const char *url, long type, int main) {
  static const char *names[] = {"webView:decidePolicyForNavigationAction:decisionHandler:", "webView:didStartProvisionalNavigation:",
                                "webView:didFinishNavigation:", "webView:didFailNavigation:withError:", "webViewWebContentProcessDidTerminate:",
                                "webView:didFailProvisionalNavigation:withError:"};
  SEL s = sel_registerName(names[step]); Method m = find_method(delegate->isa, s);
  if (step == 0) {
    id a = pooled(new(ActionC)); a->p[0] = objc_retain_(req_make(RequestC, 0, fo_url(url))); a->p[1] = objc_retain_(frame(main)); a->p[2] = (void *)type;
    struct blk b = {_NSConcreteGlobalBlock, 0, 0, deciding, (void *)&plain}; decided = -1;
    ((void (*)(id, SEL, id, id, void *))m->imp)(delegate, s, web, a, &b);
    return decided;
  }
  if (step == 4) ((void (*)(id, SEL, id))m->imp)(delegate, s, web);
  else if (step == 3 || step == 5) ((void (*)(id, SEL, id, id, id))m->imp)(delegate, s, web, NULL, pooled(new(objc_getClass("NSError"))));
  else ((void (*)(id, SEL, id, id))m->imp)(delegate, s, web, NULL);
  return 1;
}

/* iOS's share sheet (t135_backups): what it was given, where its popover comes from, what is presented */
static Class SheetC, PopoverC, PresenterC;
int fo_ipad;   /* 1: a sheet has a popover */
void fo_set_ipad(int on) { fo_ipad = on; }
static id fo_presented, fo_popover; static char *last_shared;
static double popover_at[4];
const char *fo_last_shared(void) { return last_shared ? last_shared : ""; }
int fo_sheet(int what) { return what == 0 ? fo_presented != NULL : what == 1 ? fo_popover && fo_popover->p[0] != NULL : fo_popover ? (int)(long)fo_popover->p[1] : -1; }
double fo_popover_at(int i) { return popover_at[i]; }
int fo_sheet_alive(void) { return fo_presented ? fo_presented->rc : 0; }
id fo_presenter(void) { id o = new(PresenterC); o->p[0] = new(ViewC); return o; }
static id sheet_init(id o, SEL s, id items, id own) { keep(&last_shared, text(((id *)items->p[0])[0])); return o; }
static id sheet_popover(id o, SEL s) { if (!fo_ipad) return NULL; if (!o->p[0]) { o->p[0] = fo_popover = new(PopoverC); fo_popover->p[1] = (void *)15; } return o->p[0]; }
static void pop_view(id o, SEL s, id v) { o->p[0] = objc_retain_(v); }
static void pop_rect(id o, SEL s, CGRect r) { popover_at[0] = r.x; popover_at[1] = r.y; popover_at[2] = r.w; popover_at[3] = r.h; }
static void pop_arrows(id o, SEL s, unsigned long on) { o->p[1] = (void *)on; }
static id pres_view(id o, SEL s) { return o->p[0]; }
static void pres_show(id o, SEL s, id sheet, int animated, void *then) { fo_presented = objc_retain_(sheet); }

/* a system that lacks a method (put 1: has it again) */
void fo_lacks(const char *cls, const char *sel, int put) {
  static struct meth *gone; Class c = objc_getClass(cls); if (cls[0] == '+') c = objc_getClass(cls + 1)->isa;
  if (put) { put_method(c, gone->name, gone->imp, gone->types); return; }
  for (unsigned i = 0; i < c->nm; i++) if (c->m[i]->name == sel_registerName(sel)) { gone = c->m[i]; c->m[i] = c->m[--c->nm]; return; }
}

static Class def(const char *name, Class super) { return reg(make(super, name)); }
#define I(c, s, t, f) put_method(c, sel_registerName(s), (IMP)f, t)
#define C(c, s, t, f) put_method(c->isa, sel_registerName(s), (IMP)f, t)
#define RECT "{CGRect={CGPoint=dd}{CGSize=dd}}"
__attribute__((constructor)) static void setup(void) {
  s_dealloc = sel_registerName("dealloc");
  NSObjectC = def("NSObject", NULL);
  C(NSObjectC, "alloc", "@@:", o_alloc); C(NSObjectC, "new", "@@:", o_new);
  I(NSObjectC, "init", "@@:", o_self); I(NSObjectC, "retain", "@@:", o_retain); I(NSObjectC, "release", "v@:", o_release);
  I(NSObjectC, "autorelease", "@@:", o_autorelease); I(NSObjectC, "dealloc", "v@:", o_dealloc); I(NSObjectC, "finalize", "v@:", o_nop);
  I(NSObjectC, "isKindOfClass:", "B@:#", o_kind); I(NSObjectC, "respondsToSelector:", "B@::", o_responds);
  I(NSObjectC, "hash", "Q@:", o_hash); I(NSObjectC, "description", "@@:", obj_desc); I(NSObjectC, "debugDescription", "@@:", obj_desc);
  I(NSObjectC, "setValue:forKey:", "v@:@@", o_set2);
  ProtocolC = def("Protocol", NSObjectC);
  StringC = def("NSString", NSObjectC); def("NSMutableString", StringC); C(StringC, "stringWithUTF8String:", "@@:*", str_make);
  C(StringC, "stringWithString:", "@@:@", str_copy);
  I(StringC, "UTF8String", "*@:", str_utf8); I(StringC, "length", "Q@:", str_len); I(StringC, "isEqualToString:", "B@:@", str_eq);
  I(StringC, "description", "@@:", str_desc); I(StringC, "dealloc", "v@:", str_dealloc);
  Class ValueC = def("NSValue", NSObjectC);
  NumberC = def("NSNumber", ValueC); C(NumberC, "numberWithBool:", "@@:B", num_bool); C(NumberC, "numberWithLong:", "@@:q", num_long);
  C(NumberC, "numberWithDouble:", "@@:d", num_double); I(NumberC, "objCType", "*@:", num_type); I(NumberC, "boolValue", "B@:", num_b);
  I(NumberC, "longLongValue", "q@:", num_ll); I(NumberC, "unsignedLongLongValue", "Q@:", num_ll); I(NumberC, "doubleValue", "d@:", num_d);
  def("NSDecimalNumber", NumberC); def("NSData", NSObjectC);
  ArrayC = def("NSArray", NSObjectC); MutArrayC = def("NSMutableArray", ArrayC); C(MutArrayC, "arrayWithCapacity:", "@@:Q", arr_new);
  I(MutArrayC, "addObject:", "v@:@", arr_add); I(ArrayC, "count", "Q@:", arr_count); I(ArrayC, "objectAtIndex:", "@@:Q", arr_at); I(ArrayC, "dealloc", "v@:", arr_dealloc);
  DictC = def("NSDictionary", NSObjectC); MutDictC = def("NSMutableDictionary", DictC);
  Class ErrorC = def("NSError", NSObjectC); I(ErrorC, "localizedDescription", "@@:", err_text); I(ErrorC, "code", "q@:", err_code);
  NullC = def("NSNull", NSObjectC); C(NullC, "null", "@@:", null_null);
  URLC = def("NSURL", NSObjectC); C(URLC, "URLWithString:", "@@:@", url_make); C(URLC, "fileURLWithPath:isDirectory:", "@@:@B", url_file);
  I(URLC, "isFileURL", "B@:", url_isfile); I(URLC, "absoluteString", "@@:", url_abs); I(URLC, "dealloc", "v@:", str_dealloc);
  Class Req = def("NSURLRequest", NSObjectC); RequestC = def("NSMutableURLRequest", Req); C(RequestC, "requestWithURL:", "@@:@", req_make);
  I(Req, "URL", "@@:", req_url); I(RequestC, "setValue:forHTTPHeaderField:", "v@:@@", req_header); I(Req, "dealloc", "v@:", req_dealloc);
  Class Responder = def("UIResponder", NSObjectC); I(Responder, "becomeFirstResponder", "B@:", o_self); I(Responder, "isFirstResponder", "B@:", frame_main);
  ViewC = def("UIView", Responder); I(ViewC, "bounds", RECT "@:", v_rect); I(ViewC, "frame", RECT "@:", v_rect);
  I(ViewC, "setFrame:", "v@:" RECT, v_setrect); I(ViewC, "superview", "@@:", v_super); I(ViewC, "addSubview:", "v@:@", v_add);
  I(ViewC, "initWithFrame:", "@@:" RECT, v_init); I(ViewC, "insertSubview:atIndex:", "v@:@q", v_insert);
  I(ViewC, "removeFromSuperview", "v@:", v_removed); I(ViewC, "subviews", "@@:", v_subviews); I(ViewC, "window", "@@:", v_window);
  I(ViewC, "setHidden:", "v@:B", o_set); I(ViewC, "setOpaque:", "v@:B", o_set); I(ViewC, "setBackgroundColor:", "v@:@", o_set);
  I(ViewC, "setUserInteractionEnabled:", "v@:B", o_set); I(ViewC, "setAutoresizingMask:", "v@:Q", o_set);
  I(ViewC, "convertPoint:toView:", "{CGPoint=dd}@:{CGPoint=dd}@", v_convert); I(ViewC, "clipsToBounds", "B@:", v_clips); I(ViewC, "setClipsToBounds:", "v@:B", v_setclips);
  I(ViewC, "setAlpha:", "v@:d", v_setalpha); I(ViewC, "alpha", "d@:", v_alpha); I(ViewC, "bringSubviewToFront:", "v@:@", o_set);
  ScrollC = def("UIScrollView", ViewC); I(ScrollC, "setBouncesZoom:", "v@:B", o_set); I(ScrollC, "setContentInsetAdjustmentBehavior:", "v@:q", o_set);
  ColorC = def("UIColor", NSObjectC); C(ColorC, "colorWithRed:green:blue:alpha:", "@@:dddd", color);
  ConfigC = def("WKWebViewConfiguration", NSObjectC); I(ConfigC, "userContentController", "@@:", conf_controller); I(ConfigC, "preferences", "@@:", conf_prefs);
  I(ConfigC, "setAllowsInlineMediaPlayback:", "v@:B", o_set); I(ConfigC, "setMediaTypesRequiringUserActionForPlayback:", "v@:Q", o_set);
  I(ConfigC, "setUserContentController:", "v@:@", o_set);
  WorldC = def("WKContentWorld", NSObjectC); C(WorldC, "pageWorld", "@@:", world);
  ScriptC = def("WKUserScript", NSObjectC); I(ScriptC, "initWithSource:injectionTime:forMainFrameOnly:", "@@:@qB", scr_init); I(ScriptC, "dealloc", "v@:", scr_dealloc);
  ControllerC = def("WKUserContentController", NSObjectC); I(ControllerC, "addUserScript:", "v@:@", con_add); I(ControllerC, "removeAllUserScripts", "v@:", con_clear);
  I(ControllerC, "userScripts", "@@:", con_scripts); I(ControllerC, "addScriptMessageHandler:name:", "v@:@@", con_handler);
  I(ControllerC, "addScriptMessageHandlerWithReply:contentWorld:name:", "v@:@@@", con_handler3); I(ControllerC, "removeAllScriptMessageHandlers", "v@:", con_nohandlers);
  FrameC = def("WKFrameInfo", NSObjectC); I(FrameC, "isMainFrame", "B@:", frame_main);
  MessageC = def("WKScriptMessage", NSObjectC); I(MessageC, "body", "@@:", msg_body); I(MessageC, "name", "@@:", msg_name); I(MessageC, "frameInfo", "@@:", msg_frame);
  I(MessageC, "webView", "@@:", msg_web);
  ActionC = def("WKNavigationAction", NSObjectC); I(ActionC, "request", "@@:", act_request); I(ActionC, "targetFrame", "@@:", act_frame); I(ActionC, "navigationType", "q@:", act_type);
  ListC = def("WKBackForwardList", NSObjectC); I(ListC, "backItem", "@@:", list_item); I(ListC, "forwardItem", "@@:", list_item);
  WebC = def("WKWebView", ViewC); I(WebC, "initWithFrame:configuration:", "@@:" RECT "@", web_init);
  I(WebC, "setNavigationDelegate:", "v@:@", o_set); I(WebC, "setUIDelegate:", "v@:@", o_set); I(WebC, "_setInputDelegate:", "v@:@", o_set);
  I(WebC, "setAllowsLinkPreview:", "v@:B", o_set); I(WebC, "scrollView", "@@:", web_scroll); I(WebC, "setInspectable:", "v@:B", o_set);
  I(WebC, "URL", "@@:", web_url); I(WebC, "title", "@@:", web_title); I(WebC, "loadRequest:", "@@:@", web_load); I(WebC, "loadHTMLString:baseURL:", "@@:@@", web_loadhtml);
  I(WebC, "loadFileURL:allowingReadAccessToURL:", "@@:@@", web_loadhtml); I(WebC, "reload", "@@:", web_reload); I(WebC, "stopLoading", "v@:", o_nop);
  I(WebC, "backForwardList", "@@:", web_list); I(WebC, "setUnderPageBackgroundColor:", "v@:@", o_set);
  I(WebC, "evaluateJavaScript:completionHandler:", "v@:@@?", web_eval);
  C(ArrayC, "arrayWithObject:", "@@:@", arr_one); C(URLC, "fileURLWithPath:", "@@:@", url_path);
  PresenterC = def("UIViewController", Responder); I(PresenterC, "view", "@@:", pres_view);
  I(PresenterC, "presentViewController:animated:completion:", "v@:@B@?", pres_show);
  SheetC = def("UIActivityViewController", PresenterC); I(SheetC, "initWithActivityItems:applicationActivities:", "@@:@@", sheet_init);
  I(SheetC, "setOverrideUserInterfaceStyle:", "v@:q", o_set); I(SheetC, "popoverPresentationController", "@@:", sheet_popover);
  PopoverC = def("UIPopoverPresentationController", NSObjectC); I(PopoverC, "setSourceView:", "v@:@", pop_view);
  I(PopoverC, "setSourceRect:", "v@:" RECT, pop_rect); I(PopoverC, "setPermittedArrowDirections:", "v@:Q", pop_arrows);
}
