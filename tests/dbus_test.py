import subprocess,sys,threading,os
from pathlib import Path
sys.path.insert(0,str(Path(sys.argv[1]).resolve()) if len(sys.argv)>1 and sys.argv[1].endswith('.zip') else str(Path(__file__).resolve().parents[1]/'src'))
import verify
verify.Receiver()
code=verify.source(":1.23")
test="""let workspace={windowList:()=>[
  {resourceClass:'systemsettings',normalWindow:true,opacity:.86},
  {resourceClass:'systemsettings',normalWindow:false,opacity:1},
  {resourceClass:'org.kde.systemsettings',normalWindow:true,opacity:.85},
  {resourceClass:'firefox',normalWindow:true,opacity:.78}]};
function callDBus(a,b,c,d,p){if(a!==':1.23'||p!=='[86,85]')throw new Error(p);console.log("JS window check OK")}
"""
subprocess.run(["node","-e",test+code],check=True)
if "--session" not in sys.argv:sys.exit(0)
with verify.Receiver() as channel:
    # Test client on a second real private D-Bus connection.
    from gi.repository import Gio,GLib
    c=Gio.bus_get_sync(Gio.BusType.SESSION,None)
    name=c.get_unique_name()
    result=[]
    def send():
        p=GLib.Variant("(s)",("[86,86]",))
        answer=c.call_sync(channel.name,"/Indigo","local.indigo.Check","Report",p,None,Gio.DBusCallFlags.NONE,3500,None)
        result.append(answer.unpack())
    t=threading.Thread(target=send);t.start()
    reply=channel.receive(name.encode());t.join()
    assert reply==[86,86] and result==[()],(reply,result)
    assert channel.receive(b":99.987",.07) is None
print("Session D-Bus handshake OK")
