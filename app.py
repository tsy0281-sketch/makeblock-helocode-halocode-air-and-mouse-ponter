import json, math, os, queue, threading, time, subprocess
import customtkinter as ctk
import serial, serial.tools.list_ports
import vgamepad as vg
from pynput.mouse import Controller, Button
from pynput.keyboard import Listener, Key, KeyCode
from PIL import Image, ImageDraw
import pystray
from tkinter import Canvas, StringVar

TITLE = "HaloCode Studio & Wheel"
COLORS = [(0,150,255),(0,255,80),(180,0,255),(255,30,30),(255,200,0),(255,50,150),(255,255,255)]
BG, PANEL, MUTED, CYAN = "#080d16", "#111b2a", "#91a3b8", "#43d9ff"
CFG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")
def load_cfg():
    try:
        with open(CFG, encoding="utf-8") as f: return json.load(f)
    except (OSError, ValueError): return {}
def angle(a, b): return (a-b+180) % 360 - 180
class OneEuro:
    def __init__(self): self.x = self.dx = self.t = None
    def __call__(self, x, t):
        if self.t is None: self.x,self.t=x,t; return x
        dt=max(.001,t-self.t); d=(x-self.x)/dt; ad=1/(1+1/(2*math.pi*dt)); dh=ad*d+(1-ad)*(self.dx or 0); a=1/(1+1/(2*math.pi*(1+.05*abs(dh)))*1/dt); self.x=a*x+(1-a)*self.x; self.dx,self.t=dh,t; return self.x
class App(ctk.CTk):
    def __init__(self):
        super().__init__(); ctk.set_appearance_mode("dark"); self.title(TITLE); self.geometry("1180x800"); self.minsize(960,680); self.configure(fg_color=BG)
        cfg=load_cfg(); self.mode=cfg.get("mode","Air Mouse"); self.color=int(cfg.get("color",0))%7; self.bright=float(cfg.get("brightness",.8)); self.lock=float(cfg.get("lock",55)); self.dead=float(cfg.get("deadzone",.04)); self.curve=cfg.get("curve","Smooth"); self.invert_x=bool(cfg.get("invert_x",False)); self.invert_y=bool(cfg.get("invert_y",False)); self.pad_pedals=bool(cfg.get("pad_pedals",False)); self.paused=False; self.center=None; self.last=[0]*4; self.last_btn=0; self.clicks=0; self.release_t=0; self.down_t=0; self.freeze=0; self.events=queue.Queue(); self.data={"yaw":0,"pitch":0,"roll":0,"steer":0,"gas":0,"brake":0,"touch":[0]*4,"btn":0}; self.stop=threading.Event(); self.ser=None; self.gamepad=None; self.mouse=Controller(); self.fx=OneEuro(); self.fy=OneEuro(); self.tray=None
        try: self.gamepad=vg.VX360Gamepad()
        except Exception as e: self.log("Gamepad unavailable: "+str(e))
        self.build(); self.bind("<Escape>",lambda e:self.withdraw()); self.protocol("WM_DELETE_WINDOW",self.hide); self.listener=Listener(on_press=self.key); self.listener.start(); threading.Thread(target=self.reader,daemon=True).start(); self.after(16,self.tick)
    def build(self):
        top=ctk.CTkFrame(self,fg_color=BG); top.pack(fill="x",padx=24,pady=(18,10)); ctk.CTkLabel(top,text="HALOCODE  /  STUDIO & WHEEL",font=("Segoe UI",22,"bold"),text_color="white").pack(side="left"); self.status=ctk.CTkLabel(top,text="SEARCHING FOR CH340",text_color=MUTED); self.status.pack(side="right")
        body=ctk.CTkFrame(self,fg_color=BG); body.pack(fill="both",expand=True,padx=20,pady=8); left=ctk.CTkFrame(body,fg_color=PANEL,corner_radius=18); left.pack(side="left",fill="both",expand=True,padx=5); right=ctk.CTkFrame(body,fg_color=PANEL,corner_radius=18,width=330); right.pack(side="right",fill="y",padx=5); right.pack_propagate(False)
        self.canvas=Canvas(left,bg=PANEL,highlightthickness=0); self.canvas.pack(fill="both",expand=True,padx=8,pady=8); self.canvas.bind("<Configure>",lambda e:self.draw())
        ctk.CTkLabel(right,text="CONTROL DECK",font=("Segoe UI",15,"bold")).pack(anchor="w",padx=18,pady=(18,8))
        self.modevar=StringVar(value=self.mode); ctk.CTkSegmentedButton(right,values=["Air Mouse","Steering Wheel","Gamepad"],variable=self.modevar,command=self.setmode).pack(fill="x",padx=14,pady=6)
        self.mode_note=ctk.CTkLabel(right,text="",text_color=MUTED,wraplength=290); self.mode_note.pack(anchor="w",padx=18,pady=5)
        self.add_slider(right,"Steering lock",30,90,self.lock,lambda v:self.setv("lock",v)); self.add_slider(right,"Center deadzone",0,.25,self.dead,lambda v:self.setv("deadzone",v)); ctk.CTkOptionMenu(right,values=["Linear","Smooth","Twitchy"],command=lambda v:self.setv("curve",v)).pack(fill="x",padx=14,pady=5)
        self.pedal=ctk.CTkSwitch(right,text="Gas / brake: touchpads 0 / 1",command=self.toggle_pedals); self.pedal.select() if self.pad_pedals else None; self.pedal.pack(anchor="w",padx=16,pady=7)
        ctk.CTkLabel(right,text="LED PREVIEW",text_color=MUTED).pack(anchor="w",padx=18,pady=(14,3)); self.colorbtn=ctk.CTkButton(right,text="Choose color",command=self.choose_color); self.colorbtn.pack(fill="x",padx=14,pady=4); self.add_slider(right,"Brightness",.05,1,self.bright,lambda v:self.setv("brightness",v))
        row=ctk.CTkFrame(right,fg_color="transparent"); row.pack(fill="x",padx=12,pady=6); self.ix=ctk.CTkSwitch(row,text="Invert X",command=lambda:self.setv("invert_x",self.ix.get())); self.ix.pack(side="left",padx=4); self.iy=ctk.CTkSwitch(row,text="Invert Y",command=lambda:self.setv("invert_y",self.iy.get())); self.iy.pack(side="left",padx=4); self.ix.select() if self.invert_x else None; self.iy.select() if self.invert_y else None
        row2=ctk.CTkFrame(right,fg_color="transparent"); row2.pack(fill="x",padx=12,pady=4); ctk.CTkButton(row2,text="Pause / Resume",command=self.pause).pack(side="left",expand=True,padx=2); ctk.CTkButton(row2,text="Mini HUD",command=self.hud).pack(side="left",expand=True,padx=2)
        row3=ctk.CTkFrame(right,fg_color="transparent"); row3.pack(fill="x",padx=12,pady=4); ctk.CTkButton(row3,text="joy.cpl",command=lambda:subprocess.Popen("joy.cpl",shell=True)).pack(side="left",expand=True,padx=2); ctk.CTkButton(row3,text="To tray",command=self.hide).pack(side="left",expand=True,padx=2)
        ctk.CTkLabel(self,text="LIVE ACTION LOG",text_color=MUTED,font=("Segoe UI",11,"bold")).pack(anchor="w",padx=28,pady=(5,2)); self.logbox=ctk.CTkTextbox(self,height=82,fg_color=PANEL); self.logbox.pack(fill="x",padx=24,pady=(0,16)); self.log("Dashboard ready. Press C to recenter."); self.setmode(self.mode)
    def add_slider(self,parent,label,lo,hi,value,cb):
        f=ctk.CTkFrame(parent,fg_color="transparent"); f.pack(fill="x",padx=14,pady=4); ctk.CTkLabel(f,text=label,text_color=MUTED).pack(anchor="w"); s=ctk.CTkSlider(f,from_=lo,to=hi,command=cb); s.set(value); s.pack(fill="x",pady=2); return s
    def setv(self,k,v): setattr(self,k,float(v) if k in ("lock","deadzone","brightness") else v); self.save()
    def save(self):
        try:
            with open(CFG,"w",encoding="utf-8") as f: json.dump({"mode":self.mode,"color":self.color,"brightness":self.bright,"lock":self.lock,"deadzone":self.dead,"curve":self.curve,"invert_x":self.invert_x,"invert_y":self.invert_y,"pad_pedals":self.pad_pedals},f,indent=2)
        except OSError: pass
    def setmode(self,v): self.mode=v if v in ("Air Mouse","Steering Wheel","Gamepad") else "Air Mouse"; self.modevar.set(self.mode); self.mode_note.configure(text={"Air Mouse":"Yaw + pitch point. Pads 0/1 click; 2/3 scroll.","Steering Wheel":"Roll steers. Pitch or pads drive pedals; 2/3 shift; center handbrake.","Gamepad":"Tilt drives left stick; pads map A / B / X / Y."}[self.mode]); self.log("Mode: "+self.mode); self.save()
    def toggle_pedals(self): self.pad_pedals=bool(self.pedal.get()); self.save()
    def choose_color(self):
        from tkinter.colorchooser import askcolor
        picked=askcolor()[0]
        if picked: COLORS[self.color]=tuple(map(int,picked)); self.colorbtn.configure(fg_color=picked); self.draw()
    def reader(self):
        while not self.stop.is_set():
            try:
                if not self.ser or not self.ser.is_open:
                    ports=serial.tools.list_ports.comports()
                    p=next((port.device for port in ports if port.device.upper()=="COM15"),None)
                    if p is None:
                        p=next((port.device for port in ports if "CH340" in port.description.upper() or "USB" in port.description.upper()),None)
                    if p is None:
                        time.sleep(.7)
                        continue
                    self.ser=serial.Serial(p,baudrate=115200,timeout=.25)
                    self.events.put(("connected",p))
                raw=self.ser.readline()
                if not raw:
                    continue
                line=raw.decode("utf-8",errors="replace").strip()
                if not line:
                    continue
                fields=[field.strip() for field in line.split(",")]
                if len(fields)!=8:
                    self.events.put(("parse_error",f"Serial parse error ({len(fields)} fields): {line!r}"))
                    continue
                try:
                    yaw,pitch,roll=map(float,fields[:3])
                    btn=int(fields[3])
                    touches=[int(value) for value in fields[4:]]
                    if not all(math.isfinite(value) for value in (yaw,pitch,roll)):
                        raise ValueError("non-finite sensor value")
                    if btn not in (0,1) or any(value not in (0,1) for value in touches):
                        raise ValueError("button/touch values must be 0 or 1")
                except (ValueError,OverflowError) as exc:
                    self.events.put(("parse_error",f"Serial parse error: {line!r} ({exc})"))
                    continue
                self.events.put(("data",(yaw,pitch,roll,btn,touches)))
            except Exception as exc:
                self.events.put(("disconnected",str(exc)))
                try:
                    if self.ser:
                        self.ser.close()
                except Exception:
                    pass
                self.ser=None
                time.sleep(.5)
    def process(self,v):
        yaw,pitch,roll,btn,t=v; now=time.time(); d=self.data
        if self.center is None or (t[0] and t[1]): self.center=(yaw,pitch,roll); self.log("Recentered")
        x,y,z=(angle(yaw,self.center[0]),angle(pitch,self.center[1]),angle(roll,self.center[2])); d.update(yaw=x,pitch=y,roll=z,touch=t,btn=btn,steer=max(-1,min(1,z/self.lock)))
        if btn and not self.last_btn: self.down_t=now
        if btn and now-self.down_t>.35: self.bright=max(.05,self.bright-.012); self.save()
        if not btn and self.last_btn:
            if now-self.down_t<.35: self.clicks+=1; self.release_t=now
            else: self.bright=min(1,self.bright+.1); self.save()
        self.last_btn=btn
        if self.clicks and now-self.release_t>.35:
            if self.clicks==1:self.pause()
            elif self.clicks==2:self.setmode({"Air Mouse":"Steering Wheel","Steering Wheel":"Gamepad","Gamepad":"Air Mouse"}[self.mode])
            elif self.clicks>=3:self.color=(self.color+1)%7; self.draw(); self.save()
            self.clicks=0
        if self.paused: self.last=t; return
        if self.mode=="Air Mouse":
            if (t[0] and not self.last[0]) or (t[1] and not self.last[1]): self.freeze=now+.15
            if now>self.freeze:
                sx=1 if self.invert_x else -1; sy=1 if self.invert_y else -1; sw,sh=self.winfo_screenwidth(),self.winfo_screenheight(); self.mouse.position=(int(self.fx((max(-1,min(1,x/38))*sx+1)*sw/2,now)),int(self.fy((max(-1,min(1,y/38))*sy+1)*sh/2,now)))
            if t[0] and not self.last[0]:self.mouse.press(Button.left)
            if not t[0] and self.last[0]:self.mouse.release(Button.left)
            if t[1] and not self.last[1]:self.mouse.press(Button.right)
            if not t[1] and self.last[1]:self.mouse.release(Button.right)
            if t[2] and not self.last[2]:self.mouse.scroll(0,1)
            if t[3] and not self.last[3]:self.mouse.scroll(0,-1)
        else: self.drive_gamepad(x,y,z,t,btn,now)
        self.last=t
    def drive_gamepad(self,x,y,z,t,btn,now):
        if not self.gamepad:return
        sx=max(-1,min(1,z/self.lock)); sy=max(-1,min(1,-y/45)) if self.mode=="Steering Wheel" else max(-1,min(1,-y/45)); dz=self.dead
        if abs(sx)<dz:sx=0
        if self.curve=="Smooth":sx=math.copysign(abs(sx)**1.4,sx)
        if self.curve=="Twitchy":sx=math.copysign(abs(sx)**.7,sx)
        try:
            self.gamepad.left_joystick_float(x_value_float=sx,y_value_float=sy)
            pads=t if (self.mode=="Gamepad" or self.mode=="Steering Wheel" and self.pad_pedals) else [0]*4
            for i,b in enumerate([vg.XUSB_BUTTON.XUSB_GAMEPAD_A,vg.XUSB_BUTTON.XUSB_GAMEPAD_B,vg.XUSB_BUTTON.XUSB_GAMEPAD_X,vg.XUSB_BUTTON.XUSB_GAMEPAD_Y]): self.gamepad.press_button(button=b) if pads[i] else self.gamepad.release_button(button=b)
            if self.mode=="Steering Wheel":
                gas=max(0,min(1,-y/45)) if not self.pad_pedals else float(t[0]); brake=max(0,min(1,y/45)) if not self.pad_pedals else float(t[1]); self.gamepad.left_trigger_float(gas); self.gamepad.right_trigger_float(brake)
                for pad,button in ((2,vg.XUSB_BUTTON.XUSB_GAMEPAD_X),(3,vg.XUSB_BUTTON.XUSB_GAMEPAD_Y)):
                    if t[pad] and not self.last[pad]: self.gamepad.press_button(button=button)
                    elif not t[pad]: self.gamepad.release_button(button=button)
                if btn:self.gamepad.press_button(button=vg.XUSB_BUTTON.XUSB_GAMEPAD_A)
                else:self.gamepad.release_button(button=vg.XUSB_BUTTON.XUSB_GAMEPAD_A)
                d=self.data; d["gas"],d["brake"]=gas,brake
            self.gamepad.update()
        except Exception as e:self.log("Gamepad: "+str(e))
    def key(self,key):
        if key==KeyCode.from_char("c"): self.center=None
    def pause(self): self.paused=not self.paused; self.log("Paused" if self.paused else "Resumed");
    def log(self,msg):
        if hasattr(self,"logbox"):
            self.logbox.insert("end",time.strftime("%H:%M:%S  ")+msg+"\n"); self.logbox.see("end")
    def hud(self):
        w=ctk.CTkToplevel(self); w.title("HaloCode HUD"); w.geometry("250x100+30+30"); w.attributes("-topmost",True); self.hudlabel=ctk.CTkLabel(w,text="Waiting for HaloCode",font=("Segoe UI",14)); self.hudlabel.pack(expand=True); self.hudwin=w
    def hide(self):
        self.withdraw()
        if self.tray:return
        im=Image.new("RGB",(64,64),(8,13,22)); d=ImageDraw.Draw(im); d.ellipse((8,8,56,56),outline=(67,217,255),width=5); d.ellipse((27,27,37,37),fill=(240,190,90))
        self.tray=pystray.Icon("halocode",im,TITLE,pystray.Menu(pystray.MenuItem("Open",lambda:self.after(0,self.show)),pystray.MenuItem("Quit",lambda:self.after(0,self.quit)))) ; threading.Thread(target=self.tray.run,daemon=True).start()
    def show(self): self.deiconify(); self.lift()
    def tick(self):
        try:
            while True:
                kind,val=self.events.get_nowait()
                if kind=="data":self.process(val)
                elif kind=="connected":self.status.configure(text="CONNECTED  /  "+val,text_color="#63e6a5"); self.log("Serial connected: "+val)
                elif kind=="parse_error":self.log(val)
                else:self.status.configure(text="RECONNECTING",text_color="#ffbd62"); self.log("Serial disconnected: "+val)
        except queue.Empty: pass
        self.draw(); self.after(16,self.tick)
    def draw(self):
        if not hasattr(self,"canvas"):return
        c=self.canvas; c.delete("all"); w=max(400,c.winfo_width()); h=max(400,c.winfo_height()); x0=w*.29; y0=h*.40; rad=min(w*.19,h*.27,150); rgb=COLORS[self.color]; col="#%02x%02x%02x"%tuple(int(v*self.bright) for v in rgb)
        c.create_text(w*.5,24,text="SENSOR ARRAY   /   60 HZ",fill=MUTED,font=("Segoe UI",10,"bold")); c.create_oval(x0-rad,y0-rad,x0+rad,y0+rad,outline="#26384e",width=2)
        for i in range(12):
            a=2*math.pi*i/12-math.pi/2; px=x0+(rad-8)*math.cos(a); py=y0+(rad-8)*math.sin(a); c.create_oval(px-9,py-9,px+9,py+9,fill=col,outline="")
        c.create_oval(x0-24,y0-24,x0+24,y0+24,fill="#d9ad58",outline="#ffe2a1",width=2); c.create_text(x0,y0+rad+27,text="CENTER  •  0",fill="#d8b866",font=("Segoe UI",10,"bold"))
        for i in range(4):
            a=2*math.pi*i/4-math.pi/2; px=x0+(rad+38)*math.cos(a); py=y0+(rad+38)*math.sin(a); c.create_oval(px-13,py-13,px+13,py+13,fill="#f0be65" if self.data["touch"][i] else "#59482a",outline="#ffe2a1"); c.create_text(px,py,text=str(i),fill="#15120a",font=("Segoe UI",10,"bold"))
        # Tilt horizon
        hx,hy=w*.72,h*.30; hr=min(90,w*.12); pitch=self.data["pitch"]; roll=self.data["roll"]; c.create_text(hx,hy-hr-20,text="HORIZON  /  TILT",fill=MUTED,font=("Segoe UI",10,"bold")); c.create_oval(hx-hr,hy-hr,hx+hr,hy+hr,outline="#40536a",width=2); off=max(-hr,min(hr,pitch*1.2)); c.create_line(hx-hr*.7,hy+off,hx+hr*.7,hy+off,fill=CYAN,width=3); c.create_oval(hx-6,hy-6,hx+6,hy+6,fill="#f3c767",outline="")
        vals=[("YAW",self.data["yaw"]), ("PITCH",pitch),("ROLL",roll),("STEER",self.data["steer"]*100)]; bx=w*.54; by=h*.56
        for i,(name,val) in enumerate(vals):
            yy=by+i*43; c.create_text(bx,yy,text=name,anchor="w",fill=MUTED,font=("Segoe UI",9,"bold")); c.create_rectangle(bx,yy+9,bx+min(230,w*.33),yy+19,fill="#1c2a3c",outline=""); width=min(230,w*.33); c.create_rectangle(bx+width/2,yy+9,bx+width/2+max(-width/2,min(width/2,val/90*width/2)),yy+19,fill=CYAN,outline=""); c.create_text(bx+width+36,yy+14,text=f"{val: .1f}°",fill="white",font=("Segoe UI",9))
        # Wheel and pedals
        wx,wy=w*.31,h*.82; wr=min(52,h*.11); c.create_text(wx,wy-wr-16,text="STEERING WHEEL",fill=MUTED,font=("Segoe UI",9,"bold")); a=math.radians(self.data["roll"]); c.create_oval(wx-wr,wy-wr,wx+wr,wy+wr,outline="#40536a",width=8); c.create_line(wx,wy,wx+wr*.8*math.sin(a),wy-wr*.8*math.cos(a),fill=CYAN,width=5)
        for j,(label,val,color) in enumerate((("GAS",self.data["gas"],"#59e4a7"),("BRAKE",self.data["brake"],"#ff6c7c"))):
            xx=w*.55+j*85; c.create_text(xx,wy-wr-16,text=label,fill=MUTED,font=("Segoe UI",9,"bold")); c.create_rectangle(xx-13,wy-wr,xx+13,wy+wr,fill="#1c2a3c",outline=""); c.create_rectangle(xx-13,wy+wr-(2*wr*val),xx+13,wy+wr,fill=color,outline="")
        if hasattr(self,"hudlabel"):
            try:self.hudlabel.configure(text=f"{self.mode}   •   Yaw {self.data['yaw']:.1f}°   Roll {self.data['roll']:.1f}°")
            except Exception:pass
    def quit(self):
        self.stop.set()
        try:
            if self.ser:self.ser.close()
            if self.gamepad:self.gamepad.reset(); self.gamepad.update()
            self.listener.stop()
            if self.tray:self.tray.stop()
        except Exception:pass
        self.destroy()
if __name__=="__main__":
    app=App(); app.mainloop()

