"""One-shot KWin check. The only payload is the opacity of matching Settings windows."""
import ctypes as C
import contextlib, re, secrets, time, tempfile
from pathlib import Path
import settings as s

JS=r"""(function() {
    var values=[], windows=workspace.windowList();
    for(var i=0;i<windows.length;i++) {
        var w=windows[i];
        if(w.normalWindow && /^PATTERN$/.test(String(w.resourceClass)))
            values.push(Math.round(100*w.opacity));
    }
    callDBus("ADDRESS","/Indigo","local.indigo.Check","Report",JSON.stringify(values));
})();"""
DBUS="org.freedesktop.DBus"
SERVICE="org.kde.KWin"
SCRIPT=(SERVICE,"/Scripting","org.kde.kwin.Scripting")

class Receiver:
    """Short-lived private D-Bus destination. No listener for other clients' traffic."""
    def __init__(self):
        ptr,chars,n=C.c_void_p,C.c_char_p,C.c_int
        self.api=C.CDLL("libsystemd.so.0")
        def bind(name,ret,*args):
            f=getattr(self.api,"sd_bus_"+name)
            f.argtypes=args
            f.restype=ret
            return f
        self.open=bind("open_user",n,C.POINTER(ptr))
        self.unique=bind("get_unique_name",n,ptr,C.POINTER(chars))
        self.process=bind("process",n,ptr,C.POINTER(ptr))
        self.wait=bind("wait",n,ptr,C.c_uint64)
        self.finish=bind("flush_close_unref",ptr,ptr)
        self.unref=bind("message_unref",ptr,ptr)
        self.method=bind("message_is_method_call",n,ptr,chars,chars)
        self.path=bind("message_get_path",chars,ptr)
        self.sender=bind("message_get_sender",chars,ptr)
        self.sig=bind("message_get_signature",chars,ptr,n)
        self.string=bind("message_read_basic",n,ptr,C.c_char,ptr)
        self.reply=bind("reply_method_return",n,ptr,chars)
        self.channel=ptr()
    def __enter__(self):
        dst=C.c_char_p()
        if self.open(C.byref(self.channel))<0:raise OSError("Нет D-Bus")
        if self.unique(self.channel,C.byref(dst))<0 or not re.fullmatch(rb":[0-9.]+",dst.value or b""):
            self.finish(self.channel)
            raise OSError("Не получен обратный адрес D-Bus.")
        self.name=dst.value.decode("ascii")
        return self
    def __exit__(self,*_):
        self.finish(self.channel)
    def receive(self,expected,timeout=1.4):
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            msg=C.c_void_p()
            n=self.process(self.channel,C.byref(msg))
            if n<0:return None
            if n==0:
                if self.wait(self.channel,65000)<0:return None
                continue
            if not msg.value:continue
            try:
                if (self.sender(msg)!=expected or self.path(msg)!=b"/Indigo" or
                    self.method(msg,b"local.indigo.Check",b"Report")!=1 or self.sig(msg,1)!=b"s"):continue
                answer=C.c_char_p()
                if self.string(msg,b"s",C.byref(answer))!=1:return None
                self.reply(msg,b"")
                data=s.json.loads(answer.value)
                if isinstance(data,list) and all(type(x)==int and 0<=x<=100 for x in data):return data
                return None
            finally:self.unref(msg)
        return None

def source(addr):
    return JS.replace("^PATTERN$",s.PATTERN).replace("ADDRESS",addr)

def live():
    name="indigo-check-"+secrets.token_hex(7)
    try:
        sender=s.bus("call",DBUS,"/org/freedesktop/DBus",DBUS,"GetNameOwner","s",SERVICE).encode("ascii")
        with Receiver() as channel,tempfile.TemporaryDirectory(prefix="indigo-check-") as tmp:
            path=Path(tmp)/"check.js"
            path.write_text(source(channel.name))
            sid=s.bus("call",*SCRIPT,"loadScript","ss",str(path),name)
            if type(sid)!=int or sid<0:return None
            try:
                s.bus("call",SERVICE,"/Scripting/Script"+str(sid),"org.kde.kwin.Script","run")
                return channel.receive(sender)
            finally:
                with contextlib.suppress(Exception):s.bus("call",*SCRIPT,"unloadScript","s",name)
    except Exception:return None
