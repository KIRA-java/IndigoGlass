// Fixture for the trusted Plasma scripts from the checkout. No desktop required.
const fs = require("node:fs");
const vm = require("node:vm");
const state = process.env.HOME + "/session.json";
const p = fs.existsSync(state) ? JSON.parse(fs.readFileSync(state)) : {
  id: 2, location: "bottom", screen: 0, height: 40, offset: 0,
  alignment: "left", lengthMode: "fill", maximumLength: 1920,
  minimumLength: 0, hiding: "none", floating: true, opacity: "adaptive", locked: false,
  items: ["icontasks", "systemtray", "digitalclock"].map((kind,i)=>({
    id: i+1, index: i, type: "org.kde.plasma."+kind, values: {}
  }))
};
function connect(w) {
  function key(k) { return [].concat(w.currentConfigGroup || []).join("/")+"/"+k }
  w.readConfig=(k, fallback)=> w.values[key(k)] ?? fallback;
  w.writeConfig=(k, v)=>{ w.values[key(k)] = v };
  w.reloadConfig=()=>{};
  w.remove=()=>{ p.items=p.items.filter(x=>x.id!==w.id) };
  return w;
}
p.items.forEach(connect);
p.widgets=kind=>p.items.filter(w=>!kind || w.type===kind);
p.addWidget=type=>{
  const w=connect({type, index:p.items.length, id:81, values:{}});
  p.items.push(w);
  return w;
};
const result=[];
const ctx={print:text=>result.push(text),panels:()=>[p],
           panelById:id=>id===p.id?p:null, currentActivity:()=>"activity",
           screenGeometry:()=>({width:1920}),desktopsForActivity:()=>[]};
vm.runInNewContext(fs.readFileSync(0,"utf8"),ctx,{timeout:3000});
fs.writeFileSync(state,JSON.stringify(p));
console.log(JSON.stringify({data:[result.join("\n")]}));
