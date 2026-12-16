"""NocSSH: Windows GUI for OpenSSH tunnels."""
import json, os, sys, time, subprocess, shutil, threading, secrets
from pathlib import Path
from PySide6.QtCore import Qt, QObject, Signal, QTimer
from PySide6.QtGui import QAction
from PySide6.QtWidgets import *
BASE=Path(os.environ.get("APPDATA",Path.home()))/"NocSSH"
CFG=BASE/"config.json"
def read_config():
 try:return json.loads(CFG.read_text(encoding="utf-8"))
 except:return {"tunnels":[]}
def save(data):
 BASE.mkdir(parents=True,exist_ok=True);CFG.write_text(json.dumps(data,indent=2),encoding="utf-8")
def record(text):
 BASE.mkdir(parents=True,exist_ok=True)
 with (BASE/"events.log").open("a",encoding="utf-8") as f:f.write(time.strftime("%F %T ")+text+"\n")
class Events(QObject): changed=Signal(str,str)
class SSH:
 def __init__(self,ev):self.ev=ev;self.procs={};self.stopids=set()
 def cmd(self,t):
  ssh=shutil.which("ssh.exe") or "ssh.exe"
  kind=t.get("type","local"); bind=t.get("bind","127.0.0.1")
  if kind=="local":forward=["-L",f"{bind}:{t['local']}:{t['dest']}:{t['destport']}"]
  elif kind=="remote":forward=["-R",f"{bind}:{t['destport']}:{t['dest']}:{t['local']}"]
  else:forward=["-D",f"{bind}:{t['local']}"]
  return [ssh,"-p",str(t.get("port",22)),"-i",t["key"],"-o","BatchMode=yes","-o","ExitOnForwardFailure=yes","-o","ServerAliveInterval=30","-N",*forward,f"{t['user']}@{t['host']}"]
 def start(self,t):
  i=t["id"];self.stopids.discard(i)
  if i in self.procs and self.procs[i].poll() is None:return
  try:p=subprocess.Popen(self.cmd(t),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0));self.procs[i]=p;self.ev.changed.emit(i,"Connexion…");threading.Thread(target=self.watch,args=(t,p),daemon=True).start()
  except Exception as e:record(str(e));self.ev.changed.emit(i,"Erreur")
 def watch(self,t,p):
  i=t["id"];delay=1
  while i not in self.stopids:
   if p.poll() is None:self.ev.changed.emit(i,"Connecté");time.sleep(2);continue
   if i in self.stopids:break
   err=p.stderr.read().decode(errors="replace").strip();record(f"{t['name']}: {err}");self.ev.changed.emit(i,"Reconnexion…");time.sleep(delay);delay=min(60,delay*2)
   if i not in self.stopids:
    try:p=subprocess.Popen(self.cmd(t),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0));self.procs[i]=p
    except Exception as e:record(str(e))
 def stop(self,i):
  self.stopids.add(i);p=self.procs.get(i)
  if p and p.poll() is None:p.terminate()
  self.ev.changed.emit(i,"Déconnecté")
class Editor(QDialog):
 def __init__(self,t=None,parent=None):
  super().__init__(parent);self.t=t or {};self.setWindowTitle("Tunnel SSH");f=QFormLayout(self);self.e={}
  for k,label,val in [("name","Nom",""),("host","Serveur",""),("user","Utilisateur",""),("key","Clé privée",""),("bind","Adresse locale","127.0.0.1"),("dest","Hôte cible","localhost")]:
   x=QLineEdit(str(self.t.get(k,val)));self.e[k]=x
   if k=="key":
    w=QWidget();h=QHBoxLayout(w);h.setContentsMargins(0,0,0,0);h.addWidget(x);b=QPushButton("…");b.clicked.connect(lambda _,z=x:z.setText(QFileDialog.getOpenFileName(self,"Clé privée")[0] or z.text()));h.addWidget(b);f.addRow(label,w)
   else:f.addRow(label,x)
  self.kind=QComboBox();self.kind.addItems(["local","remote","socks"]);self.kind.setCurrentText(self.t.get("type","local"));f.addRow("Type",self.kind)
  for k,label,default in [("port","Port SSH",22),("local","Port local",8080),("destport","Port distant",80)]:
   x=QSpinBox();x.setRange(1,65535);x.setValue(int(self.t.get(k,default)));self.e[k]=x;f.addRow(label,x)
  self.auto=QCheckBox("Démarrer automatiquement");self.auto.setChecked(self.t.get("auto",False));f.addRow("",self.auto);b=QPushButton("Enregistrer");b.clicked.connect(self.accept);f.addRow("",b)
 def value(self):
  d={k:(x.value() if isinstance(x,QSpinBox) else x.text().strip()) for k,x in self.e.items()};d.update(id=self.t.get("id",secrets.token_hex(8)),type=self.kind.currentText(),auto=self.auto.isChecked());return d
class App(QMainWindow):
 def __init__(self):
  super().__init__();self.data=read_config();self.ev=Events();self.ssh=SSH(self.ev);self.states={};self.setWindowTitle("NocSSH");self.setFixedSize(500,660)
  root=QWidget();self.setCentralWidget(root);v=QVBoxLayout(root);head=QHBoxLayout();title=QLabel("NOCSSH");title.setStyleSheet("font-size:18px;font-weight:bold;color:#c9ff43");head.addWidget(title);head.addStretch();gear=QPushButton("⚙");gear.clicked.connect(self.settings);head.addWidget(gear);v.addLayout(head)
  self.status=QLabel("Déconnecté");self.status.setAlignment(Qt.AlignCenter);self.status.setStyleSheet("font-size:32px;color:#e78686");v.addWidget(self.status)
  allb=QPushButton("Connecter / déconnecter tout");allb.clicked.connect(self.all);v.addWidget(allb);self.list=QListWidget();v.addWidget(self.list,1)
  row=QHBoxLayout();add=QPushButton("+ Tunnel");add.clicked.connect(self.add);imp=QPushButton("Importer SSH config");imp.clicked.connect(self.import_config);row.addWidget(add);row.addWidget(imp);v.addLayout(row)
  self.ev.changed.connect(self.changed);self.tray=QSystemTrayIcon(self);menu=QMenu()
  for name,fn in [("Ouvrir",self.showNormal),("Connecter",self.all),("Déconnecter",self.stop_all),("Quitter",self.quit)]:
   a=QAction(name,self);a.triggered.connect(fn);menu.addAction(a)
  self.tray.setContextMenu(menu);self.tray.show();self.refresh()
  app=QApplication.instance();app.setQuitOnLastWindowClosed(False);app.setStyleSheet("QWidget{background:#071019;color:#e6edf2;font:14px 'Segoe UI'} QPushButton{background:#14232d;border:1px solid #263944;border-radius:10px;padding:9px} QListWidget{background:#0d1922;border:0;border-radius:12px}")
  QTimer.singleShot(500,lambda:[self.ssh.start(t) for t in self.data["tunnels"] if t.get("auto")])
 def refresh(self):
  self.list.clear()
  for t in self.data["tunnels"]:
   item=QListWidgetItem();w=QWidget();h=QHBoxLayout(w);col=QVBoxLayout();col.addWidget(QLabel(t["name"]));col.addWidget(QLabel(f"{t['user']}@{t['host']}:{t.get('port',22)} · {t['type']}"));h.addLayout(col,1)
   for label,fn in [("SSH",lambda _,x=t:self.terminal(x)),("✎",lambda _,x=t:self.edit(x)),("×",lambda _,x=t:self.delete(x)),(self.states.get(t["id"],"OFF"),lambda _,x=t:self.toggle(x))]:
    b=QPushButton(label);b.clicked.connect(fn);h.addWidget(b)
   self.list.addItem(item);item.setSizeHint(w.sizeHint());self.list.setItemWidget(item,w)
 def changed(self,i,s):
  self.states[i]=s;active=any(x=="Connecté" for x in self.states.values());self.status.setText("Connecté" if active else "Déconnecté");self.status.setStyleSheet("font-size:32px;color:"+("#c9ff43" if active else "#e78686"));self.refresh()
  self.tray.showMessage("NocSSH",s,QSystemTrayIcon.Information,2000)
 def toggle(self,t):
  if self.states.get(t["id"]) in ("Connecté","Connexion…","Reconnexion…"):self.ssh.stop(t["id"])
  else:self.ssh.start(t)
 def all(self):
  if any(s in ("Connecté","Connexion…","Reconnexion…") for s in self.states.values()):self.stop_all()
  else:
   for t in self.data["tunnels"]:self.ssh.start(t)
 def stop_all(self):
  for i in list(self.ssh.procs):self.ssh.stop(i)
 def add(self):
  d=Editor(parent=self)
  if d.exec():self.data["tunnels"].append(d.value());save(self.data);self.refresh()
 def edit(self,t):
  d=Editor(t,self)
  if d.exec():self.ssh.stop(t["id"]);self.data["tunnels"][self.data["tunnels"].index(t)]=d.value();save(self.data);self.refresh()
 def delete(self,t):self.ssh.stop(t["id"]);self.data["tunnels"].remove(t);save(self.data);self.refresh()
 def terminal(self,t):
  ssh=shutil.which("ssh.exe") or "ssh.exe";args=[ssh,"-p",str(t.get("port",22)),"-i",t["key"],f"{t['user']}@{t['host']}"]
  try:subprocess.Popen(["wt.exe","new-tab","--",*args])
  except:subprocess.Popen(["powershell.exe","-NoExit","-Command"," ".join(args)])
 def import_config(self):
  p=Path.home()/".ssh"/"config"
  if not p.exists():QMessageBox.information(self,"Import","~/.ssh/config introuvable");return
  rows=[];cur=None
  for line in p.read_text(errors="replace").splitlines():
   z=line.split(None,1)
   if not z:continue
   if z[0].lower()=="host" and len(z)>1:
    if cur:rows.append(cur)
    cur={"id":secrets.token_hex(8),"name":z[1],"host":z[1],"user":"","key":"","port":22,"type":"local","bind":"127.0.0.1","local":8080,"dest":"localhost","destport":80,"auto":False}
   elif cur and len(z)>1:
    key,val=z[0].lower(),z[1]
    if key=="hostname":cur["host"]=val
    elif key=="user":cur["user"]=val
    elif key=="port":cur["port"]=int(val)
    elif key=="identityfile":cur["key"]=str(Path.home()/".ssh"/val)
  if cur:rows.append(cur)
  self.data["tunnels"]+=rows;save(self.data);self.refresh()
 def settings(self):
  d=QDialog(self);d.setWindowTitle("Paramètres");v=QVBoxLayout(d);v.addWidget(QLabel("Les clés restent sur votre disque. Utilisez ssh-agent pour les clés avec passphrase."));b=QPushButton("Fermer");b.clicked.connect(d.accept);v.addWidget(b);d.exec()
 def closeEvent(self,e):e.ignore();self.hide();self.tray.showMessage("NocSSH","Actif dans la zone de notification",QSystemTrayIcon.Information,2000)
 def quit(self):self.stop_all();QApplication.quit()
if __name__=="__main__":
 app=QApplication(sys.argv);w=App();w.show();sys.exit(app.exec())
